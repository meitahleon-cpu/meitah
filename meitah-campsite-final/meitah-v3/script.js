/* ============================================
   MEITAH CAMPSITE — MAIN JAVASCRIPT
   Booking logic, animations, M-Pesa, WhatsApp
   ============================================ */

'use strict';

// ── DOM Ready ──────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  initNav();
  initParticles();
  initScrollReveal();
  initTestimonials();
  initBookingForm();
  initContactForm();
  initGallery();
  initNavHighlight();
  setMinDates();
});

// ── Navigation ─────────────────────────────────
function initNav() {
  const navbar = document.getElementById('navbar');
  const navToggle = document.getElementById('navToggle');
  const navLinks = document.getElementById('navLinks');

  window.addEventListener('scroll', () => {
    if (window.scrollY > 60) navbar.classList.add('scrolled');
    else navbar.classList.remove('scrolled');
  }, { passive: true });

  navToggle.addEventListener('click', () => {
    navLinks.classList.toggle('open');
    navToggle.classList.toggle('active');
  });

  // Close menu on link click
  navLinks.querySelectorAll('a').forEach(link => {
    link.addEventListener('click', () => {
      navLinks.classList.remove('open');
      navToggle.classList.remove('active');
    });
  });
}

// ── Active nav highlight on scroll ─────────────
function initNavHighlight() {
  const sections = document.querySelectorAll('section[id]');
  const navLinks = document.querySelectorAll('.nav-link');

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        navLinks.forEach(l => l.classList.remove('active'));
        const active = document.querySelector(`.nav-link[href="#${entry.target.id}"]`);
        if (active) active.classList.add('active');
      }
    });
  }, { threshold: 0.4 });

  sections.forEach(s => observer.observe(s));
}

// ── Particle Effect (stars / fireflies) ────────
function initParticles() {
  const container = document.getElementById('particles');
  if (!container) return;

  for (let i = 0; i < 60; i++) {
    const p = document.createElement('div');
    const size = Math.random() * 3 + 1;
    const isFirefly = Math.random() > 0.7;

    Object.assign(p.style, {
      position: 'absolute',
      width: size + 'px',
      height: size + 'px',
      borderRadius: '50%',
      left: Math.random() * 100 + '%',
      top: Math.random() * 100 + '%',
      background: isFirefly ? `rgba(${201 + Math.random()*20},${162 + Math.random()*20},${39 + Math.random()*20}, ${0.4 + Math.random()*0.4})` : `rgba(255,255,255,${0.2 + Math.random()*0.5})`,
      animation: `twinkle ${2 + Math.random() * 4}s ${Math.random() * 4}s infinite alternate ease-in-out`,
    });
    container.appendChild(p);
  }

  // Inject keyframes
  if (!document.getElementById('particle-style')) {
    const style = document.createElement('style');
    style.id = 'particle-style';
    style.textContent = `
      @keyframes twinkle {
        from { opacity: 0.1; transform: scale(0.8); }
        to { opacity: 1; transform: scale(1.2); }
      }
    `;
    document.head.appendChild(style);
  }
}

// ── Scroll Reveal ──────────────────────────────
function initScrollReveal() {
  const targets = document.querySelectorAll(
    '.team-card, .accomm-card, .activity-card, .about-text, .about-visual, .contact-info, .contact-form-wrap, .booking-info, .booking-form-wrap, .gallery-item, .value-item'
  );
  targets.forEach((el, i) => {
    el.classList.add('reveal');
    el.style.transitionDelay = ((i % 4) * 0.1) + 's';
  });

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        e.target.classList.add('visible');
        observer.unobserve(e.target);
      }
    });
  }, { threshold: 0.12 });

  targets.forEach(t => observer.observe(t));
}

// ── Testimonials Carousel ──────────────────────
function initTestimonials() {
  const cards = document.querySelectorAll('.testimonial-card');
  const dots = document.querySelectorAll('.dot');
  let current = 0;
  let timer;

  function goTo(idx) {
    cards[current].classList.remove('active');
    dots[current].classList.remove('active');
    current = (idx + cards.length) % cards.length;
    cards[current].classList.add('active');
    dots[current].classList.add('active');
  }

  function autoPlay() {
    timer = setInterval(() => goTo(current + 1), 5000);
  }

  dots.forEach(dot => {
    dot.addEventListener('click', () => {
      clearInterval(timer);
      goTo(parseInt(dot.dataset.index));
      autoPlay();
    });
  });

  autoPlay();
}

// ── Set Min Dates ──────────────────────────────
function setMinDates() {
  const today = new Date().toISOString().split('T')[0];
  const checkIn = document.querySelector('[name="checkIn"]');
  const checkOut = document.querySelector('[name="checkOut"]');
  if (checkIn) checkIn.min = today;
  if (checkOut) checkOut.min = today;

  if (checkIn && checkOut) {
    checkIn.addEventListener('change', () => {
      checkOut.min = checkIn.value;
      if (checkOut.value && checkOut.value <= checkIn.value) {
        const d = new Date(checkIn.value);
        d.setDate(d.getDate() + 1);
        checkOut.value = d.toISOString().split('T')[0];
      }
      updatePriceSummary();
    });
    checkOut.addEventListener('change', updatePriceSummary);
  }
}

// ── Price Calculation ──────────────────────────
function updatePriceSummary() {
  const campType = document.getElementById('campTypeSelect');
  const guests = document.getElementById('guestsInput');
  const checkIn = document.querySelector('[name="checkIn"]');
  const checkOut = document.querySelector('[name="checkOut"]');
  const summary = document.getElementById('priceSummary');

  if (!campType || !guests || !checkIn || !checkOut) return;
  if (!campType.value || !guests.value || !checkIn.value || !checkOut.value) {
    summary.style.display = 'none';
    return;
  }

  const selectedOption = campType.options[campType.selectedIndex];
  const pricePerPersonPerNight = parseInt(selectedOption.dataset.price || 0);
  const numGuests = parseInt(guests.value) || 1;

  const d1 = new Date(checkIn.value);
  const d2 = new Date(checkOut.value);
  const nights = Math.max(1, Math.round((d2 - d1) / (1000 * 60 * 60 * 24)));

  const total = pricePerPersonPerNight * numGuests * nights;

  document.getElementById('ps-type').textContent = selectedOption.text.split(' –')[0];
  document.getElementById('ps-nights').textContent = nights + (nights === 1 ? ' night' : ' nights');
  document.getElementById('ps-guests').textContent = numGuests + (numGuests === 1 ? ' guest' : ' guests');
  document.getElementById('ps-total').textContent = 'KES ' + total.toLocaleString();
  summary.style.display = 'block';

  return total;
}

document.getElementById('campTypeSelect')?.addEventListener('change', updatePriceSummary);
document.getElementById('guestsInput')?.addEventListener('input', updatePriceSummary);

// ── Booking Form ───────────────────────────────
function initBookingForm() {
  const form = document.getElementById('bookingForm');
  if (!form) return;

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!validateForm(form)) return;

    const btnText = document.getElementById('btnText');
    const btnLoader = document.getElementById('btnLoader');
    const submitBtn = document.getElementById('submitBooking');

    btnText.style.display = 'none';
    btnLoader.style.display = 'inline';
    submitBtn.disabled = true;

    const data = new FormData(form);
    const payload = Object.fromEntries(data.entries());
    payload.total = updatePriceSummary();

    // Call backend M-Pesa STK Push API
    try {
      const result = await callBookingAPI(payload);
      if (result.success) {
        form.style.display = 'none';
        const success = document.getElementById('bookingSuccess');
        success.style.display = 'block';
        document.getElementById('successRef').textContent = 'Booking Reference: ' + result.reference;
      } else {
        throw new Error(result.message);
      }
    } catch (err) {
      showFormError(form, err.message || 'Payment initiation failed. Please try again or use WhatsApp.');
    } finally {
      btnText.style.display = 'inline';
      btnLoader.style.display = 'none';
      submitBtn.disabled = false;
    }
  });
}

// ── Real backend API call ───────────────────────
async function callBookingAPI(data) {
  const response = await fetch('/api/mpesa/stk-push', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok && !result.reference) {
    throw new Error(result.message || 'Server error');
  }
  return result;
}

// ── Contact Form ───────────────────────────────
function initContactForm() {
  const form = document.getElementById('contactForm');
  if (!form) return;

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!validateForm(form)) return;

    const btn = form.querySelector('button[type="submit"]');
    btn.textContent = 'Sending…';
    btn.disabled = true;

    await new Promise(r => setTimeout(r, 1200));

    document.getElementById('contactSuccess').style.display = 'block';
    form.reset();
    btn.textContent = 'Send Message';
    btn.disabled = false;

    setTimeout(() => {
      document.getElementById('contactSuccess').style.display = 'none';
    }, 5000);
  });
}

// ── Form Validation ─────────────────────────────
function validateForm(form) {
  let valid = true;
  form.querySelectorAll('[required]').forEach(input => {
    input.classList.remove('error');
    if (!input.value.trim()) {
      input.classList.add('error');
      valid = false;
    }
    if (input.type === 'email' && !isValidEmail(input.value)) {
      input.classList.add('error');
      valid = false;
    }
    if (input.type === 'tel' && input.value && !isValidKenyanPhone(input.value)) {
      input.classList.add('error');
      valid = false;
    }
  });
  if (!valid) {
    const firstError = form.querySelector('.error');
    if (firstError) firstError.focus();
  }
  return valid;
}

function isValidEmail(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

function isValidKenyanPhone(phone) {
  const cleaned = phone.replace(/\s/g, '');
  return /^(?:\+?254|0)[17]\d{8}$/.test(cleaned);
}

function showFormError(form, msg) {
  let errEl = form.querySelector('.form-error-msg');
  if (!errEl) {
    errEl = document.createElement('p');
    errEl.className = 'form-error-msg';
    errEl.style.cssText = 'color:#e53e3e;font-size:0.85rem;text-align:center;margin-top:12px;padding:10px;background:rgba(229,62,62,0.08);border-radius:8px;';
    form.appendChild(errEl);
  }
  errEl.textContent = msg;
  setTimeout(() => errEl.remove(), 5000);
}

// ── Gallery Lightbox ───────────────────────────
function initGallery() {
  const items = document.querySelectorAll('.gallery-item');
  items.forEach(item => {
    item.addEventListener('click', () => {
      const caption = item.dataset.caption || 'Meitah Campsite';
      const style = window.getComputedStyle(item);
      const bg = style.backgroundImage;
      const urlMatch = bg.match(/url\(["']?([^"')]+)["']?\)/);
      const imgUrl = urlMatch ? urlMatch[1] : '';
      openLightbox(caption, imgUrl);
    });
  });
}



function openLightbox(caption, imgUrl) {
  const lb = document.createElement('div');
  lb.style.cssText = `position:fixed;inset:0;z-index:9999;background:rgba(0,0,0,0.93);display:flex;align-items:center;justify-content:center;cursor:zoom-out;animation:fadeIn 0.2s ease;padding:20px;`;
  lb.innerHTML = `
    <div style="text-align:center;max-width:900px;width:100%;">
      <img src="${imgUrl}" alt="${caption}"
        style="width:100%;max-height:75vh;object-fit:contain;border-radius:12px;box-shadow:0 20px 60px rgba(0,0,0,0.5);display:block;margin:0 auto;"/>
      <p style="color:rgba(255,255,255,0.75);font-family:'Josefin Sans',sans-serif;font-size:0.82rem;letter-spacing:0.12em;text-transform:uppercase;margin-top:16px;">${caption}</p>
      <button onclick="this.closest('div[style]').remove()" style="margin-top:10px;color:rgba(255,255,255,0.45);font-family:'Josefin Sans',sans-serif;font-size:0.72rem;letter-spacing:0.1em;background:none;border:1px solid rgba(255,255,255,0.2);padding:7px 20px;border-radius:50px;cursor:pointer;transition:all 0.2s;">✕ Close</button>
    </div>`;
  lb.addEventListener('click', e => { if (e.target === lb) lb.remove(); });
  document.body.appendChild(lb);
}

// ── Smooth scroll for anchor links ─────────────
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
  anchor.addEventListener('click', function(e) {
    const target = document.querySelector(this.getAttribute('href'));
    if (target) {
      e.preventDefault();
      const offset = 90;
      const top = target.getBoundingClientRect().top + window.scrollY - offset;
      window.scrollTo({ top, behavior: 'smooth' });
    }
  });
});

// ── Weather Widget (optional) ──────────────────
async function fetchMaraWeather() {
  // Maasai Mara coordinates: -1.5167, 35.1500
  try {
    const res = await fetch('https://wttr.in/-1.5167,35.1500?format=j1');
    if (!res.ok) return;
    const data = await res.json();
    const current = data.current_condition[0];
    injectWeatherBadge(current.temp_C, current.weatherDesc[0].value);
  } catch {
    // Silently fail
  }
}

function injectWeatherBadge(temp, desc) {
  const hero = document.querySelector('.hero-stats');
  if (!hero) return;
  const badge = document.createElement('div');
  badge.style.cssText = 'display:flex;align-items:center;gap:6px;padding:0 20px;border-left:1px solid rgba(255,255,255,0.2);';
  badge.innerHTML = `<span style="font-family:var(--font-display);font-size:1.4rem;color:var(--gold-light)">${temp}°C</span><span style="font-size:0.65rem;color:rgba(255,255,255,0.5);text-transform:uppercase;letter-spacing:0.1em">Mara Now<br>${desc}</span>`;
  hero.appendChild(badge);
}

// Load weather after page load
window.addEventListener('load', fetchMaraWeather);

console.log('%c🦁 Meitah Campsite', 'font-size:1.2rem;font-weight:bold;color:#c9a227;');
console.log('%cMaasai Mara · Kenya · info@meitahcampsite.co.ke', 'color:#2d5a27');
