// 3D Floating Particles Animation
class ParticleSystem {
  constructor() {
    this.canvas = document.createElement("canvas")
    this.ctx = this.canvas.getContext("2d")
    this.particles = []
    this.particleCount = 50

    this.setupCanvas()
    this.createParticles()
    this.animate()

    window.addEventListener("resize", () => this.setupCanvas())
  }

  setupCanvas() {
    const container = document.getElementById("particles")
    container.appendChild(this.canvas)

    this.canvas.width = window.innerWidth
    this.canvas.height = window.innerHeight
    this.canvas.style.position = "fixed"
    this.canvas.style.top = "0"
    this.canvas.style.left = "0"
    this.canvas.style.zIndex = "-1"
    this.canvas.style.pointerEvents = "none"
  }

  createParticles() {
    for (let i = 0; i < this.particleCount; i++) {
      this.particles.push({
        x: Math.random() * this.canvas.width,
        y: Math.random() * this.canvas.height,
        z: Math.random() * 1000,
        vx: (Math.random() - 0.5) * 0.5,
        vy: (Math.random() - 0.5) * 0.5,
        vz: (Math.random() - 0.5) * 2,
        size: Math.random() * 3 + 1,
        opacity: Math.random() * 0.5 + 0.2,
        color: this.getRandomColor(),
      })
    }
  }

  getRandomColor() {
    const colors = ["#2E86AB", "#A23B72", "#F18F01", "#ECF0F1"]
    return colors[Math.floor(Math.random() * colors.length)]
  }

  updateParticles() {
    this.particles.forEach((particle) => {
      particle.x += particle.vx
      particle.y += particle.vy
      particle.z += particle.vz

      // 3D perspective effect
      const scale = 1000 / (1000 + particle.z)
      particle.screenX = particle.x * scale
      particle.screenY = particle.y * scale
      particle.screenSize = particle.size * scale

      // Wrap around edges
      if (particle.x < 0) particle.x = this.canvas.width
      if (particle.x > this.canvas.width) particle.x = 0
      if (particle.y < 0) particle.y = this.canvas.height
      if (particle.y > this.canvas.height) particle.y = 0
      if (particle.z < -1000) particle.z = 1000
      if (particle.z > 1000) particle.z = -1000
    })
  }

  drawParticles() {
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height)

    this.particles.forEach((particle) => {
      this.ctx.save()
      this.ctx.globalAlpha = particle.opacity * (1000 / (1000 + Math.abs(particle.z)))
      this.ctx.fillStyle = particle.color
      this.ctx.beginPath()
      this.ctx.arc(
        particle.screenX || particle.x,
        particle.screenY || particle.y,
        particle.screenSize || particle.size,
        0,
        Math.PI * 2,
      )
      this.ctx.fill()
      this.ctx.restore()
    })
  }

  animate() {
    this.updateParticles()
    this.drawParticles()
    requestAnimationFrame(() => this.animate())
  }
}

// Initialize particle system when DOM is loaded
document.addEventListener("DOMContentLoaded", () => {
  new ParticleSystem()
})

// Add 3D hover effects to cards
document.addEventListener("DOMContentLoaded", () => {
  const cards = document.querySelectorAll(".workflow-card, .feature-card, .stat-card")

  cards.forEach((card) => {
    card.addEventListener("mousemove", (e) => {
      const rect = card.getBoundingClientRect()
      const x = e.clientX - rect.left
      const y = e.clientY - rect.top

      const centerX = rect.width / 2
      const centerY = rect.height / 2

      const rotateX = (y - centerY) / 10
      const rotateY = (centerX - x) / 10

      card.style.transform = `perspective(1000px) rotateX(${rotateX}deg) rotateY(${rotateY}deg) translateZ(10px)`
    })

    card.addEventListener("mouseleave", () => {
      card.style.transform = "perspective(1000px) rotateX(0) rotateY(0) translateZ(0)"
    })
  })
})
