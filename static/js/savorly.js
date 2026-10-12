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
