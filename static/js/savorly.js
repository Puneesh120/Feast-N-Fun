/**
 * Savorly Platform Client Utilities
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

function selectLocation(name, details) {
  const labelEl = document.getElementById('currentLocationLabel');
  if (labelEl) {
    labelEl.textContent = name;
  }
  localStorage.setItem('savorly_blr_location', name);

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
        landmark: 'Near Metro Station'
      };
    }
  }

  localStorage.setItem('savorly_location_details', JSON.stringify(detailsObj));

  // Dispatch custom event for reactive UI updates (e.g. checkout forms)
  window.dispatchEvent(new CustomEvent('savorly:locationChanged', { detail: detailsObj }));

  closeModal('locationModal');
}

async function detectUserLocation(isUserInitiated = true) {
  const statusEl = document.getElementById('gpsLocationStatus');
  const btnText = document.getElementById('btnDetectGpsText');

  if (isUserInitiated) {
    if (statusEl) {
      statusEl.style.display = 'block';
      statusEl.style.color = 'var(--action-primary)';
      statusEl.textContent = '📍 Accessing GPS coordinates...';
    }
    if (btnText) btnText.textContent = 'Locating...';
  }

  if (!navigator.geolocation) {
    if (isUserInitiated && statusEl) {
      statusEl.textContent = 'Geolocation is not supported by your browser.';
      if (btnText) btnText.textContent = 'Detect My Current Location (GPS)';
    }
    return;
  }

  navigator.geolocation.getCurrentPosition(
    async (position) => {
      const lat = position.coords.latitude;
      const lng = position.coords.longitude;
      const nearestHub = findNearestBengaluruHub(lat, lng);

      let finalName = nearestHub.name;
      let finalDetails = { ...nearestHub, lat, lng };

      // Optional Reverse Geocode via OpenStreetMap Nominatim with timeout
      try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 2000);
        const res = await fetch(`https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}&addressdetails=1`, {
          signal: controller.signal
        });
        clearTimeout(timeoutId);

        if (res.ok) {
          const data = await res.json();
          const addr = data.address || {};
          const locality = addr.suburb || addr.neighbourhood || addr.residential || addr.city_district || addr.road || addr.village || addr.town || addr.city;
          const city = addr.city || addr.state_district || 'Bengaluru';
          const postcode = addr.postcode || nearestHub.pincode;

          if (locality) {
            finalName = `${locality}, ${city}`;
            finalDetails = {
              name: finalName,
              area: locality,
              city: city,
              pincode: postcode,
              landmark: addr.road ? `Near ${addr.road}` : nearestHub.landmark,
              lat,
              lng
            };
          }
        }
      } catch (e) {
        // Fall back to mathematical nearest Bengaluru hub smoothly
      }

      selectLocation(finalName, finalDetails);

      if (isUserInitiated) {
        if (statusEl) {
          statusEl.style.color = 'var(--status-success)';
          statusEl.textContent = `✓ Detected: ${finalName}`;
        }
        if (btnText) btnText.textContent = 'Location Detected!';
        setTimeout(() => {
          closeModal('locationModal');
          if (btnText) btnText.textContent = 'Detect My Current Location (GPS)';
          if (statusEl) statusEl.style.display = 'none';
        }, 800);
      }
    },
    (err) => {
      console.warn('Geolocation error:', err.message);
      if (isUserInitiated) {
        if (statusEl) {
          statusEl.style.color = 'var(--status-error)';
          if (err.code === 1) {
            statusEl.textContent = 'Location access denied. Please allow location access in your browser or select an area below.';
          } else {
            statusEl.textContent = 'Unable to pinpoint GPS. Selecting closest Bengaluru hub.';
          }
        }
        if (btnText) btnText.textContent = 'Detect My Current Location (GPS)';
      }
    },
    { timeout: 7000, enableHighAccuracy: true, maximumAge: 60000 }
  );
}

// Initialise saved or auto-detected location
document.addEventListener('DOMContentLoaded', () => {
  const saved = localStorage.getItem('savorly_blr_location');
  if (saved) {
    const el = document.getElementById('currentLocationLabel');
    if (el) el.textContent = saved;
  } else {
    // Auto-detect silently on initial visit
    detectUserLocation(false);
  }
});
