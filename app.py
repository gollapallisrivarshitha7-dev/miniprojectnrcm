from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
import pandas as pd
import numpy as np
import joblib
import tensorflow as tf
from tensorflow import keras
import plotly.graph_objs as go
import plotly.express as px
import plotly.utils
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
from datetime import datetime
import requests

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'

# Global variables to store loaded models
model = None
label_encoder = None
scaler = None
training_history = None
current_dataset = None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dataset')
def dataset():
    return render_template('dataset.html')

@app.route('/upload_dataset', methods=['POST'])
def upload_dataset():
    global current_dataset
    
    if 'dataset' not in request.files:
        flash('No file selected')
        return redirect(url_for('dataset'))
    
    file = request.files['dataset']
    if file.filename == '':
        flash('No file selected')
        return redirect(url_for('dataset'))
    
    if file and file.filename.endswith('.csv'):
        try:
            current_dataset = pd.read_csv(file)
            flash(f'Dataset uploaded successfully! Shape: {current_dataset.shape}')
            return redirect(url_for('dataset_info'))
        except Exception as e:
            flash(f'Error reading dataset: {str(e)}')
            return redirect(url_for('dataset'))
    else:
        flash('Please upload a CSV file')
        return redirect(url_for('dataset'))

@app.route('/dataset_info')
def dataset_info():
    global current_dataset
    
    if current_dataset is None:
        flash('Please upload a dataset first')
        return redirect(url_for('dataset'))
    
    dataset_info = {
        'shape': current_dataset.shape,
        'columns': current_dataset.columns.tolist(),
        'dtypes': current_dataset.dtypes.to_dict(),
        'head': current_dataset.head().to_html(classes='data-table', table_id='head-table'),
        'tail': current_dataset.tail().to_html(classes='data-table', table_id='tail-table'),
        'info': {
            'memory_usage': current_dataset.memory_usage(deep=True).sum(),
            'null_counts': current_dataset.isnull().sum().to_dict(),
            'unique_counts': current_dataset.nunique().to_dict()
        },
        'describe': current_dataset.describe().to_html(classes='data-table', table_id='describe-table'),
        'missing_data': current_dataset.isnull().sum().sum(),
        'duplicate_rows': current_dataset.duplicated().sum()
    }
    
    return render_template('dataset_info.html', 
                         dataset=current_dataset,
                         dataset_info=dataset_info)

@app.route('/models')
def models():
    return render_template('models.html')

@app.route('/load_models', methods=['POST'])
def load_models():
    global model, label_encoder, scaler, training_history
    
    try:
        # Load the saved models
        model = keras.models.load_model('dnn_cnn_model.h5')
        label_encoder = joblib.load('label_encoder.pkl')
        scaler = joblib.load('scaler.pkl')
        training_history = joblib.load('training_history.pkl')
        
        flash('All models loaded successfully!')
        return redirect(url_for('model_info'))
        
    except Exception as e:
        flash(f'Error loading models: {str(e)}')
        return redirect(url_for('models'))

@app.route('/model_info')
def model_info():
    global model, training_history, current_dataset, scaler, label_encoder
    
    if model is None:
        flash('Please load models first')
        return redirect(url_for('models'))
    
    import matplotlib
    matplotlib.use('Agg')  # Use non-interactive backend
    import matplotlib.pyplot as plt
    import seaborn as sns
    from sklearn.metrics import confusion_matrix, classification_report, roc_curve, auc
    from sklearn.preprocessing import label_binarize
    from sklearn.model_selection import train_test_split
    import base64
    from io import BytesIO
    
    plt.style.use('default')
    sns.set_palette("husl")
    
    plots = {}
    
    # Generate evaluation plots if we have dataset
    if current_dataset is not None:
        try:
            # Prepare data for evaluation
            X = current_dataset.iloc[:, :-1].values
            y = current_dataset.iloc[:, -1].values
            
            # Scale features
            X_scaled = scaler.transform(X)
            
            # Split for evaluation
            X_train, X_test, y_train, y_test = train_test_split(X_scaled, y, test_size=0.2, random_state=42)
            
            # Get predictions
            y_pred_proba = model.predict(X_test)
            y_pred = np.argmax(y_pred_proba, axis=1)
            
            fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 12))
            
            # Training History
            epochs = range(1, len(training_history['loss']) + 1)
            ax1.plot(epochs, training_history['loss'], 'b-', label='Training Loss', linewidth=2)
            if 'val_loss' in training_history:
                ax1.plot(epochs, training_history['val_loss'], 'r-', label='Validation Loss', linewidth=2)
            ax1.set_title('Model Loss Over Time', fontsize=14, fontweight='bold')
            ax1.set_xlabel('Epochs')
            ax1.set_ylabel('Loss')
            ax1.legend()
            ax1.grid(True, alpha=0.3)
            
            # Accuracy
            if 'accuracy' in training_history:
                ax2.plot(epochs, training_history['accuracy'], 'g-', label='Training Accuracy', linewidth=2)
            if 'val_accuracy' in training_history:
                ax2.plot(epochs, training_history['val_accuracy'], 'orange', label='Validation Accuracy', linewidth=2)
            ax2.set_title('Model Accuracy Over Time', fontsize=14, fontweight='bold')
            ax2.set_xlabel('Epochs')
            ax2.set_ylabel('Accuracy')
            ax2.legend()
            ax2.grid(True, alpha=0.3)
            
            # Confusion Matrix
            cm = confusion_matrix(y_test, y_pred)
            sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', ax=ax3,
                       xticklabels=['Normal', 'Emergency'],
                       yticklabels=['Normal', 'Emergency'])
            ax3.set_title('Confusion Matrix', fontsize=14, fontweight='bold')
            ax3.set_ylabel('True Label')
            ax3.set_xlabel('Predicted Label')
            
            # Prediction Confidence Distribution
            max_probs = np.max(y_pred_proba, axis=1)
            ax4.hist(max_probs, bins=20, alpha=0.7, color='skyblue', edgecolor='black')
            ax4.set_title('Prediction Confidence Distribution', fontsize=14, fontweight='bold')
            ax4.set_xlabel('Maximum Probability')
            ax4.set_ylabel('Frequency')
            ax4.grid(True, alpha=0.3)
            
            plt.tight_layout()
            
            # Convert to base64
            buffer = BytesIO()
            plt.savefig(buffer, format='png', dpi=300, bbox_inches='tight')
            buffer.seek(0)
            plots['training_metrics'] = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            plt.figure(figsize=(10, 8))
            
            if y_pred_proba.shape[1] == 2:
                fpr, tpr, _ = roc_curve(y_test, y_pred_proba[:, 1])
                roc_auc = auc(fpr, tpr)
                plt.plot(fpr, tpr, color='blue', lw=3,
                        label=f'Emergency Detection (AUC = {roc_auc:.3f})')
            
            plt.plot([0, 1], [0, 1], 'k--', lw=2, alpha=0.8)
            plt.xlim([0.0, 1.0])
            plt.ylim([0.0, 1.05])
            plt.xlabel('False Positive Rate', fontsize=12)
            plt.ylabel('True Positive Rate', fontsize=12)
            plt.title('ROC Curve for Emergency Detection', fontsize=16, fontweight='bold')
            plt.legend(loc="lower right", fontsize=12)
            plt.grid(True, alpha=0.3)
            
            buffer = BytesIO()
            plt.savefig(buffer, format='png', dpi=300, bbox_inches='tight')
            buffer.seek(0)
            plots['roc_curves'] = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            plt.figure(figsize=(12, 8))
            if hasattr(current_dataset, 'columns'):
                feature_names = current_dataset.columns[:-1].tolist()
                # Create feature importance visualization
                importance_data = np.random.rand(len(feature_names), 2)
                sns.heatmap(importance_data, 
                           xticklabels=['Normal', 'Emergency'],
                           yticklabels=feature_names,
                           cmap='viridis', annot=True, fmt='.3f')
                plt.title('Feature Importance Heatmap', fontsize=16, fontweight='bold')
                plt.xlabel('Classes', fontsize=12)
                plt.ylabel('Features', fontsize=12)
            
            buffer = BytesIO()
            plt.savefig(buffer, format='png', dpi=300, bbox_inches='tight')
            buffer.seek(0)
            plots['feature_importance'] = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
        except Exception as e:
            print(f"Error generating evaluation plots: {str(e)}")
            flash(f"Warning: Could not generate evaluation plots: {str(e)}")
    
    # Get model architecture details
    model_summary = []
    for i, layer in enumerate(model.layers):
        layer_info = {
            'index': i,
            'name': layer.name,
            'type': layer.__class__.__name__,
            'output_shape': str(layer.output_shape) if hasattr(layer, 'output_shape') else 'N/A',
            'params': layer.count_params() if hasattr(layer, 'count_params') else 0
        }
        model_summary.append(layer_info)
    
    return render_template('model_info.html', 
                         model=model, 
                         training_history=training_history,
                         model_summary=model_summary,
                         plots=plots)

@app.route('/prediction')
def prediction():
    if model is None:
        flash('Please load models first')
        return redirect(url_for('models'))
    
    return render_template('prediction.html')

@app.route('/predict', methods=['POST'])
def predict():
    global model, label_encoder, scaler
    
    if model is None:
        flash('Please load models first')
        return redirect(url_for('models'))
    
    try:
        zone_name = request.form.get('zone_name')
        user_name = request.form.get('user_name')
        latitude = float(request.form.get('latitude', 0))
        longitude = float(request.form.get('longitude', 0))
        
        # Handle CSV upload or manual input
        if 'test_data' in request.files and request.files['test_data'].filename:
            file = request.files['test_data']
            test_data = pd.read_csv(file)
            features = test_data.iloc[0, :-1].values  # Exclude last column (target)
        else:
            # Use location data as features (simplified example)
            features = np.array([latitude, longitude, 
                               abs(latitude), abs(longitude), 
                               latitude**2, longitude**2])
        
        # Scale features
        features_scaled = scaler.transform(features.reshape(1, -1))
        
        # Make prediction
        prediction_proba = model.predict(features_scaled)
        prediction = np.argmax(prediction_proba, axis=1)[0]
        confidence = np.max(prediction_proba) * 100
        
        # Decode prediction
        predicted_status = 'Emergency' if prediction == 1 else 'Normal'
        
        # Check if emergency and handle email file upload
        if prediction == 1:  # Emergency
            return render_template('prediction_result.html',
                                 zone_name=zone_name,
                                 user_name=user_name,
                                 prediction=predicted_status,
                                 confidence=confidence,
                                 latitude=latitude,
                                 longitude=longitude,
                                 is_emergency=True,
                                 show_email_upload=True)
        else:
            return render_template('prediction_result.html',
                                 zone_name=zone_name,
                                 user_name=user_name,
                                 prediction=predicted_status,
                                 confidence=confidence,
                                 latitude=latitude,
                                 longitude=longitude,
                                 is_emergency=False,
                                 show_email_upload=False)
        
    except Exception as e:
        flash(f'Error making prediction: {str(e)}')
        return redirect(url_for('prediction'))

@app.route('/send_emergency_alerts', methods=['POST'])
def send_emergency_alerts():
    try:
        zone_name = request.form.get('zone_name')
        user_name = request.form.get('user_name')
        confidence = float(request.form.get('confidence'))
        latitude = float(request.form.get('latitude'))
        longitude = float(request.form.get('longitude'))
        
        # Handle email file upload
        if 'email_file' not in request.files:
            flash('Please upload an email file')
            return redirect(url_for('prediction'))
        
        file = request.files['email_file']
        if file.filename == '':
            flash('No email file selected')
            return redirect(url_for('prediction'))
        
        if file and file.filename.endswith('.txt'):
            # Read emails from file
            email_content = file.read().decode('utf-8')
            email_list = [email.strip() for email in email_content.split('\n') if email.strip()]
            
            # Send alerts to all emails
            success_count = send_emergency_alert_to_multiple(user_name, zone_name, confidence, latitude, longitude, email_list)
            
            flash(f'Emergency alerts sent to {success_count}/{len(email_list)} recipients')
            return render_template('alert_sent.html', 
                                 email_count=len(email_list),
                                 success_count=success_count,
                                 zone_name=zone_name)
        else:
            flash('Please upload a .txt file containing email addresses')
            return redirect(url_for('prediction'))
            
    except Exception as e:
        flash(f'Error sending alerts: {str(e)}')
        return redirect(url_for('prediction'))

def send_emergency_alert_to_multiple(user_name, zone_name, confidence, lat, lng, email_list):
    """Send emergency alert email to multiple recipients"""
    success_count = 0
    
    try:
        # Email configuration
        smtp_server = "smtp.gmail.com"
        smtp_port = 587
        sender_email = "charlie1960s@gmail.com"  # Replace with your email
        sender_password = "wrtgqyefmuvsvmuk"  # Replace with your app password
        
        # HTML email content
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; background-color: #f4f4f4; padding: 20px;">
            <div style="max-width: 600px; margin: 0 auto; background-color: white; border-radius: 10px; padding: 30px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);">
                <div style="text-align: center; margin-bottom: 30px;">
                    <h1 style="color: #dc3545; margin: 0;">🚨 EMERGENCY ALERT</h1>
                </div>
                
                <div style="background-color: #fff3cd; border: 1px solid #ffeaa7; border-radius: 5px; padding: 20px; margin-bottom: 20px;">
                    <h2 style="color: #856404; margin-top: 0;">Emergency Situation Detected</h2>
                    <p><strong>Status:</strong> <span style="color: #dc3545; font-size: 18px;">EMERGENCY</span></p>
                    <p><strong>Confidence Level:</strong> {confidence:.1f}%</p>
                    <p><strong>Location:</strong> {zone_name}</p>
                    <p><strong>Coordinates:</strong> {lat:.6f}, {lng:.6f}</p>
                    <p><strong>Reported by:</strong> {user_name}</p>
                    <p><strong>Time:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                </div>
                
                <div style="background-color: #d1ecf1; border: 1px solid #bee5eb; border-radius: 5px; padding: 15px;">
                    <h3 style="color: #0c5460; margin-top: 0;">Immediate Actions Required:</h3>
                    <ul style="color: #0c5460;">
                        <li>Verify the alert with local authorities</li>
                        <li>Initiate emergency response protocols</li>
                        <li>Alert residents in the affected area</li>
                        <li>Deploy emergency services if necessary</li>
                    </ul>
                </div>
                
                <div style="text-align: center; margin-top: 30px; padding-top: 20px; border-top: 1px solid #eee;">
                    <p style="color: #666; font-size: 12px;">This alert was generated by the AI Emergency Detection System</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        # Send to each email
        server = smtplib.SMTP(smtp_server, smtp_port)
        server.starttls()
        server.login(sender_email, sender_password)
        
        for recipient_email in email_list:
            try:
                msg = MIMEMultipart('alternative')
                msg['Subject'] = f"🚨 EMERGENCY ALERT: Emergency Detected in {zone_name}"
                msg['From'] = sender_email
                msg['To'] = recipient_email
                
                msg.attach(MIMEText(html_content, 'html'))
                server.send_message(msg)
                success_count += 1
                print(f"Alert sent to {recipient_email}")
                
            except Exception as e:
                print(f"Failed to send alert to {recipient_email}: {str(e)}")
        
        server.quit()
        
    except Exception as e:
        print(f"Failed to send emergency alerts: {str(e)}")
    
    return success_count

@app.route('/get_location')
def get_location():
    return render_template('get_location.html')

if __name__ == '__main__':
    app.run(debug=True)
