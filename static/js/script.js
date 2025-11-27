// Enhanced UI interactions and animations
document.addEventListener('DOMContentLoaded', function() {
    initializeAnimations();
    initializeParticles();
    initializeScrollEffects();
    initializeFormEnhancements();
    initializeDashboardTabs();
    initializeAudioFeatures();
});

// Dashboard tabs functionality
function initializeDashboardTabs() {
    const tabButtons = document.querySelectorAll('.tab-button');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabButtons.forEach(button => {
        button.addEventListener('click', () => {
            const targetTab = button.getAttribute('data-tab');
            
            // Remove active class from all buttons and contents
            tabButtons.forEach(btn => btn.classList.remove('active'));
            tabContents.forEach(content => content.classList.remove('active'));
            
            // Add active class to clicked button and corresponding content
            button.classList.add('active');
            const targetContent = document.getElementById(targetTab);
            if (targetContent) {
                targetContent.classList.add('active');
            }
        });
    });
}

// Initialize audio features circles
function initializeAudioFeatures() {
    const featureCircles = document.querySelectorAll('.feature-circle');
    
    featureCircles.forEach(circle => {
        const percentage = circle.getAttribute('data-percentage');
        if (percentage) {
            circle.style.setProperty('--percentage', percentage);
        }
    });
}

// Initialize smooth animations
function initializeAnimations() {
    // Add fade-in class to elements
    const elements = document.querySelectorAll('.stat-card, .mood-form, .hero');
    elements.forEach(el => el.classList.add('fade-in'));
    
    // Trigger animations on load
    setTimeout(() => {
        elements.forEach((el, index) => {
            setTimeout(() => {
                el.classList.add('visible');
            }, index * 200);
        });
    }, 300);
}

// Create floating particles
function initializeParticles() {
    const bgAnimation = document.querySelector('.bg-animation');
    if (!bgAnimation) return;
    
    // Create particles
    for (let i = 0; i < 15; i++) {
        const particle = document.createElement('div');
        particle.className = 'particle';
        
        const size = Math.random() * 6 + 2;
        const colors = ['var(--primary)', 'var(--secondary)', 'var(--accent)'];
        const color = colors[Math.floor(Math.random() * colors.length)];
        
        particle.style.cssText = `
            width: ${size}px;
            height: ${size}px;
            background: ${color};
            top: ${Math.random() * 100}%;
            left: ${Math.random() * 100}%;
            animation-delay: ${Math.random() * 15}s;
            opacity: ${Math.random() * 0.5 + 0.2};
        `;
        
        bgAnimation.appendChild(particle);
    }
}

// Scroll effects
function initializeScrollEffects() {
    const navbar = document.querySelector('.navbar');
    
    window.addEventListener('scroll', () => {
        if (window.scrollY > 50) {
            navbar?.classList.add('scrolled');
        } else {
            navbar?.classList.remove('scrolled');
        }
    });
    
    // Intersection Observer for scroll animations
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('visible');
            }
        });
    }, { threshold: 0.1 });
    
    document.querySelectorAll('.fade-in').forEach(el => {
        observer.observe(el);
    });
}

// Enhanced form interactions
function initializeFormEnhancements() {
    const textareas = document.querySelectorAll('.form-textarea');
    const inputs = document.querySelectorAll('.form-input');
    
    [...textareas, ...inputs].forEach(element => {
        // Add focus effects
        element.addEventListener('focus', function() {
            this.parentElement.style.transform = 'scale(1.02)';
            this.parentElement.style.transition = 'transform 0.3s ease';
        });
        
        element.addEventListener('blur', function() {
            this.parentElement.style.transform = 'scale(1)';
        });
        
        // Auto-resize textarea
        if (element.tagName === 'TEXTAREA') {
            element.addEventListener('input', function() {
                this.style.height = 'auto';
                this.style.height = this.scrollHeight + 'px';
            });
        }
    });
}

// Playlist generation functionality
let isGenerating = false;

async function generatePlaylist() {
    if (isGenerating) return;
    
    const form = document.getElementById('playlistForm');
    const moodDescription = document.getElementById('mood_description').value.trim();
    const numSongs = document.getElementById('num_songs')?.value || 20;
    const generateBtn = document.getElementById('generateBtn');
    const resultsDiv = document.getElementById('playlistResults');
    
    if (!moodDescription) {
        showNotification('Please describe your mood first!', 'error');
        return;
    }
    
    isGenerating = true;
    
    // Update button state
    if (generateBtn) {
        generateBtn.innerHTML = '<span class="loading"></span> Creating your vibe...';
        generateBtn.disabled = true;
        generateBtn.style.background = 'rgba(255, 255, 255, 0.1)';
    }
    
    try {
        const response = await fetch('/create_playlist', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                mood_description: moodDescription,
                num_songs: parseInt(numSongs)
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            displayPlaylistPreview(data.playlist_data, data.mood_description);
            showNotification('Playlist generated! Review and save to Spotify.', 'success');
        } else {
            throw new Error(data.error || 'Failed to generate playlist');
        }
        
    } catch (error) {
        console.error('Error:', error);
        showNotification(error.message || 'Failed to generate playlist. Please try again.', 'error');
    } finally {
        isGenerating = false;
        
        // Reset button
        if (generateBtn) {
            generateBtn.innerHTML = '🎵 Generate Playlist';
            generateBtn.disabled = false;
            generateBtn.style.background = '';
        }
    }
}

function displayPlaylistPreview(playlistData, moodDescription) {
    const resultsDiv = document.getElementById('playlistResults');
    if (!resultsDiv) return;
    
    const html = `
        <div class="playlist-preview glass fade-in">
            <div class="preview-header">
                <h3>🎵 Your Mood Playlist</h3>
                <p>Generated for: <em>"${moodDescription}"</em></p>
            </div>
            
            <div class="track-list">
                ${playlistData.map((track, index) => `
                    <div class="track-item" style="animation-delay: ${index * 0.1}s">
                        <span class="track-number">${index + 1}</span>
                        <div class="track-info">
                            <div class="track-name">${track.song}</div>
                            <div class="track-artist">${track.artist}</div>
                        </div>
                    </div>
                `).join('')}
            </div>
            
            <div class="preview-actions">
                <button onclick="saveToSpotify()" class="btn btn-primary">
                    💾 Save to Spotify
                </button>
                <button onclick="regeneratePlaylist()" class="btn btn-secondary">
                    🔄 Generate New
                </button>
            </div>
        </div>
    `;
    
    resultsDiv.innerHTML = html;
    resultsDiv.style.display = 'block';
    
    // Trigger animation
    setTimeout(() => {
        resultsDiv.querySelector('.playlist-preview').classList.add('visible');
    }, 100);
}

async function saveToSpotify() {
    const saveBtn = event.target;
    const originalText = saveBtn.innerHTML;
    
    saveBtn.innerHTML = '<span class="loading"></span> Saving...';
    saveBtn.disabled = true;
    
    try {
        const response = await fetch('/save_playlist', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            }
        });
        
        const data = await response.json();
        
        if (data.success) {
            showPlaylistResult(data);
            showNotification(`Playlist "${data.playlist_name}" saved to Spotify!`, 'success');
        } else {
            throw new Error(data.error || 'Failed to save playlist');
        }
        
    } catch (error) {
        console.error('Error:', error);
        showNotification(error.message || 'Failed to save playlist. Please try again.', 'error');
    } finally {
        saveBtn.innerHTML = originalText;
        saveBtn.disabled = false;
    }
}

function showPlaylistResult(data) {
    const resultsDiv = document.getElementById('playlistResults');
    if (!resultsDiv) return;
    
    const html = `
        <div class="playlist-result glass fade-in visible">
            <div class="result-header">
                <h3>✅ Playlist Created!</h3>
                <h4>"${data.playlist_name}"</h4>
            </div>
            
            <div class="result-stats">
                <div class="stat">
                    <span class="stat-number">${data.total_found}</span>
                    <span class="stat-label">Songs Found</span>
                </div>
                <div class="stat">
                    <span class="stat-number">${data.total_requested}</span>
                    <span class="stat-label">Songs Requested</span>
                </div>
            </div>
            
            <div class="result-actions">
                <a href="${data.playlist_url}" target="_blank" class="btn btn-primary">
                    🎵 Open in Spotify
                </a>
                <button onclick="location.reload()" class="btn btn-secondary">
                    🔄 Create Another
                </button>
            </div>
        </div>
    `;
    
    resultsDiv.innerHTML = html;
}

function regeneratePlaylist() {
    const resultsDiv = document.getElementById('playlistResults');
    if (resultsDiv) {
        resultsDiv.style.display = 'none';
    }
    generatePlaylist();
}

// Notification system
function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <div class="notification-content">
            <span>${message}</span>
            <button onclick="this.parentElement.parentElement.remove()" class="notification-close">×</button>
        </div>
    `;
    
    // Add styles
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 10000;
        background: var(--glass-bg);
        backdrop-filter: blur(20px);
        border: 1px solid var(--glass-border);
        border-radius: 15px;
        padding: 1rem 1.5rem;
        color: var(--text-primary);
        box-shadow: var(--glass-shadow);
        transform: translateX(400px);
        transition: transform 0.3s ease;
        max-width: 400px;
    `;
    
    if (type === 'error') {
        notification.style.borderColor = 'var(--secondary)';
    } else if (type === 'success') {
        notification.style.borderColor = 'var(--primary)';
    }
    
    document.body.appendChild(notification);
    
    // Animate in
    setTimeout(() => {
        notification.style.transform = 'translateX(0)';
    }, 100);
    
    // Auto remove
    setTimeout(() => {
        notification.style.transform = 'translateX(400px)';
        setTimeout(() => notification.remove(), 300);
    }, 5000);
}

// Add CSS for additional components
const additionalCSS = `
.playlist-preview, .playlist-result {
    margin-top: 2rem;
    padding: 2rem;
    animation: slideUp 0.5s ease;
}

.preview-header, .result-header {
    text-align: center;
    margin-bottom: 2rem;
}

.preview-header h3, .result-header h3 {
    font-size: 1.5rem;
    margin-bottom: 0.5rem;
}

.track-list {
    max-height: 400px;
    overflow-y: auto;
    margin-bottom: 2rem;
}

.track-item {
    display: flex;
    align-items: center;
    padding: 0.75rem;
    margin-bottom: 0.5rem;
    background: rgba(255, 255, 255, 0.05);
    border-radius: 10px;
    transition: all 0.3s ease;
    animation: fadeInUp 0.5s ease forwards;
    opacity: 0;
    transform: translateY(20px);
}

.track-item:hover {
    background: rgba(255, 255, 255, 0.1);
    transform: translateX(5px);
}

.track-number {
    width: 30px;
    text-align: center;
    color: var(--text-muted);
    font-weight: 600;
}

.track-info {
    flex: 1;
    margin-left: 1rem;
}

.track-name {
    font-weight: 600;
    color: var(--text-primary);
}

.track-artist {
    color: var(--text-secondary);
    font-size: 0.9rem;
}

.preview-actions, .result-actions {
    display: flex;
    gap: 1rem;
    justify-content: center;
    flex-wrap: wrap;
}

.result-stats {
    display: flex;
    justify-content: center;
    gap: 2rem;
    margin-bottom: 2rem;
}

.stat {
    text-align: center;
}

.stat-number {
    display: block;
    font-size: 2rem;
    font-weight: 700;
    color: var(--primary);
}

.stat-label {
    color: var(--text-secondary);
    font-size: 0.9rem;
}

.notification-content {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
}

.notification-close {
    background: none;
    border: none;
    color: var(--text-primary);
    font-size: 1.2rem;
    cursor: pointer;
    padding: 0;
    width: 20px;
    height: 20px;
    display: flex;
    align-items: center;
    justify-content: center;
}

@keyframes slideUp {
    from { opacity: 0; transform: translateY(30px); }
    to { opacity: 1; transform: translateY(0); }
}

@keyframes fadeInUp {
    to { opacity: 1; transform: translateY(0); }
}
`;

// Inject additional CSS
const style = document.createElement('style');
style.textContent = additionalCSS;
document.head.appendChild(style);
// Ultra Wrapped Experience JavaScript
document.addEventListener('DOMContentLoaded', function() {
    initializeUltraWrapped();
});

function initializeUltraWrapped() {
    // Animate number counters
    animateCounters();
    
    // Initialize story card interactions
    initializeStoryCards();
    
    // Animate progress circles
    animateProgressCircles();
    
    // Initialize achievement animations
    initializeAchievements();
    
    // Add scroll animations
    addScrollAnimations();
}

function animateCounters() {
    const counters = document.querySelectorAll('[data-count]');
    
    counters.forEach(counter => {
        const target = parseInt(counter.getAttribute('data-count'));
        const duration = 2000; // 2 seconds
        const increment = target / (duration / 16); // 60fps
        let current = 0;
        
        const timer = setInterval(() => {
            current += increment;
            if (current >= target) {
                current = target;
                clearInterval(timer);
            }
            
            // Format large numbers
            if (target > 1000) {
                counter.textContent = Math.floor(current).toLocaleString();
            } else {
                counter.textContent = Math.floor(current);
            }
        }, 16);
    });
}

function initializeStoryCards() {
    const storyCards = document.querySelectorAll('.story-card');
    
    storyCards.forEach((card, index) => {
        // Add hover effects
        card.addEventListener('mouseenter', () => {
            card.style.transform = 'translateY(-15px) scale(1.03)';
            card.style.boxShadow = '0 25px 50px rgba(0, 0, 0, 0.4)';
        });
        
        card.addEventListener('mouseleave', () => {
            card.style.transform = 'translateY(0) scale(1)';
            card.style.boxShadow = 'none';
        });
        
        // Add click interactions
        card.addEventListener('click', () => {
            showStoryDetail(card.getAttribute('data-story'));
        });
        
        // Stagger animation delays
        card.style.animationDelay = `${index * 0.1}s`;
    });
}

function showStoryDetail(storyType) {
    // Create modal or expanded view for story details
    const modal = document.createElement('div');
    modal.className = 'story-modal';
    modal.innerHTML = `
        <div class="story-modal-content">
            <div class="story-modal-header">
                <h2>🎵 Your ${storyType.charAt(0).toUpperCase() + storyType.slice(1)} Story</h2>
                <button class="close-modal">&times;</button>
            </div>
            <div class="story-modal-body">
                <p>Detailed insights about your ${storyType} patterns...</p>
                <!-- Add more detailed content based on story type -->
            </div>
        </div>
    `;
    
    document.body.appendChild(modal);
    
    // Animate modal appearance
    setTimeout(() => modal.classList.add('show'), 10);
    
    // Close modal functionality
    modal.querySelector('.close-modal').addEventListener('click', () => {
        modal.classList.remove('show');
        setTimeout(() => document.body.removeChild(modal), 300);
    });
    
    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.classList.remove('show');
            setTimeout(() => document.body.removeChild(modal), 300);
        }
    });
}

function animateProgressCircles() {
    const progressBars = document.querySelectorAll('.progress-bar');
    
    progressBars.forEach(bar => {
        const percentage = bar.getAttribute('data-percentage');
        const circumference = 2 * Math.PI * 45; // radius = 45
        const offset = circumference - (percentage / 100) * circumference;
        
        // Set initial state
        bar.style.strokeDasharray = circumference;
        bar.style.strokeDashoffset = circumference;
        
        // Animate to final state
        setTimeout(() => {
            bar.style.strokeDashoffset = offset;
        }, 500);
    });
}

function initializeAchievements() {
    const achievements = document.querySelectorAll('.achievement');
    
    achievements.forEach((achievement, index) => {
        if (achievement.classList.contains('unlocked')) {
            // Add celebration animation for unlocked achievements
            setTimeout(() => {
                createCelebrationEffect(achievement);
            }, index * 200);
        }
        
        // Add hover effects
        achievement.addEventListener('mouseenter', () => {
            if (achievement.classList.contains('unlocked')) {
                achievement.style.transform = 'translateY(-5px) scale(1.02)';
            }
        });
        
        achievement.addEventListener('mouseleave', () => {
            achievement.style.transform = 'translateY(0) scale(1)';
        });
    });
}

function createCelebrationEffect(element) {
    const rect = element.getBoundingClientRect();
    const centerX = rect.left + rect.width / 2;
    const centerY = rect.top + rect.height / 2;
    
    // Create confetti particles
    for (let i = 0; i < 20; i++) {
        createConfettiParticle(centerX, centerY);
    }
}

function createConfettiParticle(x, y) {
    const particle = document.createElement('div');
    particle.className = 'confetti-particle';
    particle.style.cssText = `
        position: fixed;
        width: 8px;
        height: 8px;
        background: ${['#ff006e', '#8338ec', '#00d4ff', '#ffd700'][Math.floor(Math.random() * 4)]};
        left: ${x}px;
        top: ${y}px;
        border-radius: 50%;
        pointer-events: none;
        z-index: 10000;
    `;
    
    document.body.appendChild(particle);
    
    // Animate particle
    const angle = Math.random() * Math.PI * 2;
    const velocity = 100 + Math.random() * 100;
    const gravity = 300;
    const life = 2000;
    
    let startTime = Date.now();
    
    function animateParticle() {
        const elapsed = Date.now() - startTime;
        const progress = elapsed / life;
        
        if (progress >= 1) {
            document.body.removeChild(particle);
            return;
        }
        
        const vx = Math.cos(angle) * velocity;
        const vy = Math.sin(angle) * velocity + gravity * progress;
        
        particle.style.left = (x + vx * progress) + 'px';
        particle.style.top = (y + vy * progress) + 'px';
        particle.style.opacity = 1 - progress;
        
        requestAnimationFrame(animateParticle);
    }
    
    animateParticle();
}

function addScrollAnimations() {
    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };
    
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('animate-in');
            }
        });
    }, observerOptions);
    
    // Observe elements for scroll animations
    document.querySelectorAll('.dna-card, .achievement, .story-card').forEach(el => {
        observer.observe(el);
    });
}

// Mood wheel interaction
function initializeMoodWheel() {
    const moodWheels = document.querySelectorAll('.mood-wheel');
    
    moodWheels.forEach(wheel => {
        wheel.addEventListener('click', () => {
            wheel.style.animationPlayState = 
                wheel.style.animationPlayState === 'paused' ? 'running' : 'paused';
        });
    });
}

// Discovery radar interaction
function initializeDiscoveryRadar() {
    const radars = document.querySelectorAll('.discovery-radar');
    
    radars.forEach(radar => {
        radar.addEventListener('mouseenter', () => {
            const rings = radar.querySelectorAll('.radar-ring');
            rings.forEach((ring, index) => {
                ring.style.animationDuration = '0.5s';
            });
        });
        
        radar.addEventListener('mouseleave', () => {
            const rings = radar.querySelectorAll('.radar-ring');
            rings.forEach(ring => {
                ring.style.animationDuration = '2s';
            });
        });
    });
}

// Genre bubble interactions
function initializeGenreBubbles() {
    const bubbles = document.querySelectorAll('.genre-bubble');
    
    bubbles.forEach(bubble => {
        bubble.addEventListener('click', () => {
            bubble.style.transform = 'scale(1.1)';
            bubble.style.background = 'rgba(255, 255, 255, 0.4)';
            
            setTimeout(() => {
                bubble.style.transform = 'scale(1)';
                bubble.style.background = 'rgba(255, 255, 255, 0.2)';
            }, 200);
        });
    });
}

// Initialize all interactions
document.addEventListener('DOMContentLoaded', function() {
    initializeMoodWheel();
    initializeDiscoveryRadar();
    initializeGenreBubbles();
});

// Add CSS for modal and animations
const additionalCSS = `
.story-modal {
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    background: rgba(0, 0, 0, 0.8);
    backdrop-filter: blur(10px);
    z-index: 10000;
    display: flex;
    align-items: center;
    justify-content: center;
    opacity: 0;
    transition: opacity 0.3s ease;
}

.story-modal.show {
    opacity: 1;
}

.story-modal-content {
    background: var(--glass-bg);
    border: 1px solid var(--glass-border);
    border-radius: 20px;
    padding: 2rem;
    max-width: 600px;
    width: 90%;
    max-height: 80%;
    overflow-y: auto;
    backdrop-filter: blur(20px);
    transform: translateY(50px);
    transition: transform 0.3s ease;
}

.story-modal.show .story-modal-content {
    transform: translateY(0);
}

.story-modal-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 1rem;
    padding-bottom: 1rem;
    border-bottom: 1px solid var(--glass-border);
}

.close-modal {
    background: none;
    border: none;
    font-size: 2rem;
    color: var(--text-primary);
    cursor: pointer;
    padding: 0;
    width: 40px;
    height: 40px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    transition: background 0.3s ease;
}

.close-modal:hover {
    background: rgba(255, 255, 255, 0.1);
}

.animate-in {
    animation: slideInUp 0.6s ease-out forwards;
}

@keyframes slideInUp {
    from {
        opacity: 0;
        transform: translateY(30px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}
`;

// Inject additional CSS
const styleSheet = document.createElement('style');
styleSheet.textContent = additionalCSS;
document.head.appendChild(styleSheet);
