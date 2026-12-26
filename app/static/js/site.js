
// Script Global del Sitio
document.addEventListener("DOMContentLoaded", function() {
    console.log("Lunaria: JS Cargado correctamente.");

    // Efecto de revelado al hacer scroll (para elementos con clase .reveal)
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.classList.add('active');
            }
        });
    });

    document.querySelectorAll('[data-reveal]').forEach((el) => {
        observer.observe(el);
    });
});

// Aviso al añadir un reloj a la cesta
function aviso(texto) {
    const t = document.createElement("div");
    t.className = "toast-lite";
    t.textContent = texto;
    document.body.appendChild(t);
    requestAnimationFrame(() => t.classList.add("show"));
    setTimeout(() => t.remove(), 2600);
}
if (new URLSearchParams(location.search).get("added") === "1") aviso("Añadido a la cesta");
