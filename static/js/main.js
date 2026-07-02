function copyToClipboard(elementId) {
  const el = document.getElementById(elementId);
  if (!el) return;
  navigator.clipboard.writeText(el.innerText).then(() => {
    const original = el.style.backgroundColor;
    el.style.backgroundColor = "#d4edda";
    setTimeout(() => { el.style.backgroundColor = original; }, 400);
  }).catch(() => {
    alert("Could not copy automatically. Please select and copy manually.");
  });
}
