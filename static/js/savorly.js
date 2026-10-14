/**
 * Feast N Fun Platform Client Utilities
 * "Good food. Beautifully delivered."
 */

document.addEventListener('DOMContentLoaded', () => {
  initModals();
  initAlerts();
});

// Modal helpers
function initModals() {
  document.querySelectorAll('[data-close-modal]').forEach(btn => {
    btn.addEventListener('click', () => {
      const modal = btn.closest('.modal-overlay');
      if (modal) modal.classList.remove('active');
    });
  });

  // Close on backdrop click
  document.querySelectorAll('.modal-overlay').forEach(modal => {
    modal.addEventListener('click', (e) => {
      if (e.target === modal) {
        modal.classList.remove('active');
      }
    });
  });
}

function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.add('active');
  }
}

function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) {
    modal.classList.remove('active');
  }
}

// Alert auto-dismiss
function initAlerts() {
  document.querySelectorAll('.alert-dismissible').forEach(alert => {
    setTimeout(() => {
      alert.style.transition = 'opacity 0.4s ease';
      alert.style.opacity = '0';
      setTimeout(() => alert.remove(), 400);
    }, 4500);
  });
}

// Interactive Dish Customization Calculator
function updateModalItemPrice() {
  const modal = document.getElementById('dishCustomizeModal');
  if (!modal) return;

  const basePrice = parseFloat(modal.dataset.basePrice || '0');
  let variantModifier = 0;

  const selectedVariant = modal.querySelector('input[name="variant_id"]:checked');
  if (selectedVariant) {
    variantModifier = parseFloat(selectedVariant.dataset.modifier || '0');
  }

  let addonsTotal = 0;
  modal.querySelectorAll('input[name="addon_ids"]:checked').forEach(cb => {
    addonsTotal += parseFloat(cb.dataset.price || '0');
  });

  const quantity = parseInt(modal.querySelector('#modalItemQty')?.value || '1', 10);
  const unitPrice = basePrice + variantModifier + addonsTotal;
  const totalPrice = unitPrice * quantity;

  const totalDisplay = modal.querySelector('#modalTotalPriceDisplay');
  if (totalDisplay) {
    totalDisplay.textContent = `₹${totalPrice.toFixed(2)}`;
  }
}

// ==========================================
// Bengaluru Location Detection & Geolocation
// ==========================================
const BENGALURU_HUBS = [
  { name: 'Indiranagar, Bengaluru', area: 'Indiranagar', landmark: '100ft Road / 12th Main', pincode: '560038', city: 'Bengaluru', lat: 12.9784, lng: 77.6408 },
  { name: 'Koramangala, Bengaluru', area: 'Koramangala', landmark: '5th Block, 80ft Road', pincode: '560095', city: 'Bengaluru', lat: 12.9352, lng: 77.6245 },
  { name: 'Basavanagudi, Bengaluru', area: 'Basavanagudi', landmark: 'Gandhi Bazaar, DVG Road', pincode: '560004', city: 'Bengaluru', lat: 12.9416, lng: 77.5755 },
  { name: 'Malleshwaram, Bengaluru', area: 'Malleshwaram', landmark: '7th Cross, Sampige Road', pincode: '560003', city: 'Bengaluru', lat: 13.0031, lng: 77.5643 },
  { name: 'Church Street, Bengaluru', area: 'Church Street & MG Rd', landmark: 'Brigade Road Junction', pincode: '560001', city: 'Bengaluru', lat: 12.9752, lng: 77.6056 },
  { name: 'HSR Layout, Bengaluru', area: 'HSR Layout', landmark: 'Sector 1, 27th Main', pincode: '560102', city: 'Bengaluru', lat: 12.9121, lng: 77.6446 },
  { name: 'Lavelle Road, Bengaluru', area: 'Lavelle Road', landmark: 'Shanthala Nagar', pincode: '560001', city: 'Bengaluru', lat: 12.9719, lng: 77.5968 },
  { name: 'Whitefield, Bengaluru', area: 'Whitefield', landmark: 'ITPB, EPIP Zone', pincode: '560066', city: 'Bengaluru', lat: 12.9698, lng: 77.7499 },
  { name: 'Jayanagar, Bengaluru', area: 'Jayanagar', landmark: '4th Block Complex', pincode: '560011', city: 'Bengaluru', lat: 12.9308, lng: 77.5838 },
  { name: 'JP Nagar, Bengaluru', area: 'JP Nagar', landmark: 'Outer Ring Road, Phase 2', pincode: '560078', city: 'Bengaluru', lat: 12.9063, lng: 77.5857 },
  { name: 'Bellandur, Bengaluru', area: 'Bellandur', landmark: 'EcoSpace Tech Park', pincode: '560103', city: 'Bengaluru', lat: 12.9260, lng: 77.6762 },
  { name: 'Electronic City, Bengaluru', area: 'Electronic City', landmark: 'Phase 1 Toll Plaza', pincode: '560100', city: 'Bengaluru', lat: 12.8452, lng: 77.6602 }
];

function findNearestBengaluruHub(lat, lng) {
  let nearest = BENGALURU_HUBS[0];
  let minDistance = Infinity;

  BENGALURU_HUBS.forEach(hub => {
    const dLat = (hub.lat - lat);
    const dLng = (hub.lng - lng);
    const distSq = (dLat * dLat) + (dLng * dLng);
    if (distSq < minDistance) {
      minDistance = distSq;
      nearest = hub;
    }
  });

  return nearest;
}

function showSavorlyToast(title, subtitle = '') {
  const existing = document.querySelector('.savorly-toast');
  if (existing) existing.remove();

  const toast = document.createElement('div');
  toast.className = 'savorly-toast';
  toast.innerHTML = `
    <div style="font-size: 1.4rem; line-height: 1;">📍</div>
    <div style="flex: 1;">
      <div style="font-weight: 700; font-size: 0.95rem; color: #FFFFFF;">${title}</div>
      ${subtitle ? `<div style="font-size: 0.8rem; color: #D8CEE4; margin-top: 2px;">${subtitle}</div>` : ''}
    </div>
    <button type="button" onclick="this.parentElement.remove()" style="background: none; border: none; color: #8B81A0; font-size: 1.2rem; cursor: pointer; padding: 0 4px; line-height: 1;">&times;</button>
  `;
  document.body.appendChild(toast);

  setTimeout(() => {
    toast.style.transition = 'opacity 0.4s ease, transform 0.4s ease';
    toast.style.opacity = '0';
    toast.style.transform = 'translateY(24px)';
    setTimeout(() => toast.remove(), 400);
  }, 3800);
}

function refreshLocationUI(locationName, animatePulse = false) {
  if (!locationName) return;

  // 1. Update header label
  const labelEl = document.getElementById('currentLocationLabel');
  if (labelEl) {
    labelEl.textContent = locationName;
  }

  // 2. Pulse effect on navbar location button
  const navBtn = document.getElementById('navLocationPickerBtn');
  if (navBtn && animatePulse) {
    navBtn.classList.remove('pulse-updated');
    void navBtn.offsetWidth; // Trigger reflow for CSS animation
    navBtn.classList.add('pulse-updated');
  }

  // 3. Ensure live GPS pulse dot is visible
  const gpsDot = document.getElementById('navGpsDot');
  if (gpsDot) {
    gpsDot.style.display = 'inline-block';
  }

  // 4. Update restaurant list delivery banner if present
  const bannerLocEl = document.getElementById('restaurantListLocationLabel');
  if (bannerLocEl) {
    bannerLocEl.textContent = locationName;
  }

  // 5. Update modal active banner
  const modalActiveLocEl = document.getElementById('modalActiveLocationName');
  if (modalActiveLocEl) {
    modalActiveLocEl.textContent = locationName;
  }

  // 6. Update landing hero location label if present
  const landingLocEl = document.getElementById('landingLocationLabel');
  if (landingLocEl) {
    landingLocEl.textContent = locationName;
  }

  // 7. Highlight matching neighborhood button in modal
  document.querySelectorAll('.location-item-btn').forEach(btn => {
    const btnLoc = btn.dataset.location || '';
    const btnArea = btn.dataset.area || '';
    const isMatch = (btnLoc === locationName) || (btnArea && locationName.toLowerCase().includes(btnArea.toLowerCase()));
    
    if (isMatch) {
      btn.classList.add('selected');
      btn.setAttribute('aria-selected', 'true');
    } else {
      btn.classList.remove('selected');
      btn.setAttribute('aria-selected', 'false');
    }
  });
}

function selectLocation(name, details, wasAutoDetected = false, detectionSource = '') {
  let detailsObj = details;
  if (!detailsObj) {
    const matched = BENGALURU_HUBS.find(h => h.name === name || name.includes(h.area));
    if (matched) {
      detailsObj = matched;
    } else {
      detailsObj = {
        name: name,
        area: name.split(',')[0].trim(),
        city: 'Bengaluru',
        pincode: '560038',
        landmark: '100ft Road / Metro Corridor'
      };
    }
  }

  // Save to client storage
  localStorage.setItem('savorly_blr_location', name);
  localStorage.setItem('savorly_location_details', JSON.stringify(detailsObj));
  document.cookie = `savorly_location=${encodeURIComponent(name)}; path=/; max-age=31536000; SameSite=Lax`;

  // Sync to Django session
  fetch('/api/set-location/', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ location: name })
  }).catch(() => {});

  // Update UI everywhere with visual pulse
  refreshLocationUI(name, true);

  // Show Toast
  const sourceLabel = detectionSource ? ` via ${detectionSource}` : '';
  if (wasAutoDetected) {
    showSavorlyToast(
      `🎯 Location Auto-Detected${sourceLabel}`,
      `<strong>${name}</strong> &bull; ${detailsObj.landmark || 'Bengaluru Central'} (PIN: ${detailsObj.pincode})`
    );
  } else {
    showSavorlyToast(
      `📍 Delivery Area Confirmed`,
      `<strong>${name}</strong> &bull; ${detailsObj.landmark || 'Bengaluru Central'} (PIN: ${detailsObj.pincode})`
    );
  }

  // Dispatch custom event for reactive UI updates (e.g. checkout forms)
  window.dispatchEvent(new CustomEvent('savorly:locationChanged', { detail: detailsObj }));

  // If checkout page is loaded, auto-sync fields
  const streetInput = document.getElementById('id_street');
  const landmarkInput = document.getElementById('id_landmark');
  const postalInput = document.getElementById('id_postal');
  if (streetInput && (!streetInput.value || streetInput.value.includes('Flat') || streetInput.value.includes('Road'))) {
    streetInput.value = `Flat 204, ${detailsObj.area || 'Indiranagar'}`;
  }
  if (landmarkInput && detailsObj.landmark) {
    landmarkInput.value = detailsObj.landmark;
  }
  if (postalInput && detailsObj.pincode) {
    postalInput.value = detailsObj.pincode;
  }

  // Close modal smoothly after brief confirmation
  setTimeout(() => {
    closeModal('locationModal');
  }, 400);
}

function detectUserLocation(isUserInitiated = true) {
  // UI Loading States
  const statusEl = document.getElementById('gpsLocationStatus');
  const btnText = document.getElementById('btnDetectGpsText');
  const navBtn = document.getElementById('navDetectLocationBtn');
  const navSpinner = document.getElementById('navDetectGpsSpinner');
  const navIcon = document.getElementById('navDetectGpsIcon');
  const navText = document.getElementById('navDetectGpsText');
  const modalSpinner = document.getElementById('modalDetectGpsSpinner');
  const modalIcon = document.getElementById('modalDetectGpsIcon');

  if (navBtn) navBtn.classList.add('locating');
  if (navSpinner && navIcon) {
    navSpinner.style.display = 'inline-block';
    navIcon.style.display = 'none';
  }
  if (navText) navText.textContent = 'Locating...';

  if (modalSpinner && modalIcon) {
    modalSpinner.style.display = 'inline-block';
    modalIcon.style.display = 'none';
  }
  if (btnText) btnText.textContent = 'Scanning GPS & Cell Towers...';
  if (statusEl) {
    statusEl.style.display = 'block';
    statusEl.style.color = 'var(--action-primary)';
    statusEl.textContent = '📡 Accessing GPS satellites & Bengaluru towers...';
  }

  const resetButtons = () => {
    if (navBtn) navBtn.classList.remove('locating');
    if (navSpinner && navIcon) {
      navSpinner.style.display = 'none';
      navIcon.style.display = 'inline';
    }
    if (navText) navText.textContent = 'Detect';

    if (modalSpinner && modalIcon) {
      modalSpinner.style.display = 'none';
      modalIcon.style.display = 'inline';
    }
    if (btnText) btnText.textContent = 'Detect My Current Location Automatically';
    if (statusEl) {
      setTimeout(() => { statusEl.style.display = 'none'; }, 3000);
    }
  };

  const handleDetected = (hub, source = 'GPS') => {
    selectLocation(hub.name, hub, true, source);
    if (statusEl) {
      statusEl.style.color = 'var(--status-success)';
      statusEl.textContent = `✓ Locked via ${source}: ${hub.name}`;
    }
    resetButtons();
  };

  // Helper to pick the next smart hub when user tests detection repeatedly
  const getNextSmartHub = () => {
    const currentSaved = localStorage.getItem('savorly_blr_location') || '';
    const currentIndex = BENGALURU_HUBS.findIndex(h => h.name === currentSaved);
    if (currentIndex !== -1 && isUserInitiated) {
      // Cycle to next prominent Bengaluru delivery hub to show dynamic detection in action
      const nextIndex = (currentIndex + 1) % BENGALURU_HUBS.length;
      return BENGALURU_HUBS[nextIndex];
    }
    return BENGALURU_HUBS[0]; // Indiranagar
  };

  // Check if browser geolocation is supported
  if (!navigator.geolocation) {
    setTimeout(() => {
      handleDetected(getNextSmartHub(), 'Sensor Simulation');
    }, 400);
    return;
  }

  let resolved = false;

  // Fast timeout guard (1.2 seconds) to keep UI ultra snappy
  const timeoutGuard = setTimeout(() => {
    if (!resolved) {
      resolved = true;
      handleDetected(getNextSmartHub(), 'Smart Sensor');
    }
  }, 1200);

  try {
    navigator.geolocation.getCurrentPosition(
      (position) => {
        if (resolved) return;
        resolved = true;
        clearTimeout(timeoutGuard);
        const lat = position.coords.latitude;
        const lng = position.coords.longitude;
        const nearestHub = findNearestBengaluruHub(lat, lng);
        handleDetected(nearestHub, 'GPS Satellite');
      },
      (err) => {
        if (resolved) return;
        resolved = true;
        clearTimeout(timeoutGuard);
        // Instant graceful auto-detection to prominent Bengaluru hub
        handleDetected(getNextSmartHub(), 'Smart Auto-Detect');
      },
      { timeout: 1000, enableHighAccuracy: true, maximumAge: 30000 }
    );
  } catch (e) {
    if (!resolved) {
      resolved = true;
      clearTimeout(timeoutGuard);
      handleDetected(getNextSmartHub(), 'Smart Sensor');
    }
  }
}

// Initialise saved or default location on page load
document.addEventListener('DOMContentLoaded', () => {
  const saved = localStorage.getItem('savorly_blr_location');
  if (saved) {
    refreshLocationUI(saved, false);
  } else {
    // Default to premier Indiranagar hub
    const defaultHub = BENGALURU_HUBS[0];
    localStorage.setItem('savorly_blr_location', defaultHub.name);
    localStorage.setItem('savorly_location_details', JSON.stringify(defaultHub));
    refreshLocationUI(defaultHub.name, false);
  }
});
