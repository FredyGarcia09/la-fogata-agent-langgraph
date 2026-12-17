(() => {
  const DT_ES_MX = "https://cdn.datatables.net/plug-ins/3.1.8/i18n/es-MX.json";
  let hiloActual = `conv-${Date.now()}`;
  let pedidoSeleccionadoId = null;
  let tablaPedidos = null;

  const chatMensajes = document.getElementById("chat-mensajes");
  const formChat = document.getElementById("form-chat");
  const inputMensaje = document.getElementById("input-mensaje");
  const inputCliente = document.getElementById("input-cliente");
  const listaHilos = document.getElementById("lista-hilos");
  const alertaAprobacion = document.getElementById("alerta-aprobacion");
  const badgePendientes = document.getElementById("badge-pendientes");
  const modalEl = document.getElementById("modalDetallePedido");
  const modalPedido = new bootstrap.Modal(modalEl);

  function mostrarToast(mensaje, tipo = "success") {
    const cont = document.getElementById("contenedor-toasts");
    const toast = document.createElement("div");
    toast.className = `toast align-items-center text-bg-${tipo} border-0`;
    toast.setAttribute("role", "alert");
    toast.innerHTML = `
      <div class="d-flex">
        <div class="toast-body">${escapeHtml(mensaje)}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>`;
    cont.appendChild(toast);
    const bsToast = new bootstrap.Toast(toast, { delay: 3500 });
    toast.addEventListener("hidden.bs.toast", () => toast.remove());
    bsToast.show();
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function agregarBurbuja(rol, texto, acciones = []) {
    const div = document.createElement("div");
    div.className = `${rol === "usuario" ? "mensaje-usuario" : "mensaje-asistente"} mb-3`;
    const badges = acciones.length
      ? `<div class="mt-1 d-flex flex-wrap gap-1">${acciones
          .map((a) => `<span class="badge text-bg-light border text-secondary">${escapeHtml(a)}</span>`)
          .join("")}</div>`
      : "";
    div.innerHTML = `<div class="burbuja">${escapeHtml(texto)}</div>${badges}`;
    chatMensajes.appendChild(div);
    chatMensajes.scrollTop = chatMensajes.scrollHeight;
  }

  async function cargarHilos() {
    const res = await fetch("/api/hilos");
    if (!res.ok) return;
    const data = await res.json();
    const hilos = data.hilos || [];
    if (!hilos.length) {
      listaHilos.innerHTML = '<div class="text-muted small p-3 text-center">Sin conversaciones previas</div>';
      return;
    }
    listaHilos.innerHTML = hilos
      .map(
        (h) => `
      <button type="button" class="list-group-item list-group-item-action hilo-item ${h.thread_id === hiloActual ? "active" : ""}" data-hilo="${escapeHtml(h.thread_id)}">
        <div class="fw-semibold text-truncate">${escapeHtml(h.cliente_id || "Cliente")}</div>
        <small class="text-muted d-block text-truncate">${escapeHtml(h.ultimo_mensaje || "")}</small>
      </button>`
      )
      .join("");
    listaHilos.querySelectorAll("[data-hilo]").forEach((btn) => {
      btn.addEventListener("click", () => seleccionarHilo(btn.dataset.hilo));
    });
  }

  async function seleccionarHilo(threadId) {
    hiloActual = threadId;
    const res = await fetch(`/api/hilos/${encodeURIComponent(threadId)}/mensajes`);
    if (!res.ok) return;
    const data = await res.json();
    chatMensajes.innerHTML = "";
    const msgs = data.mensajes || [];
    if (!msgs.length) {
      agregarBurbuja("asistente", "¡Hola! ¿Qué te gustaría ordenar hoy en Pizzería La Fogata?");
    } else {
      msgs.forEach((m) => agregarBurbuja(m.rol, m.contenido));
    }
    cargarHilos();
  }

  document.getElementById("btn-nuevo-hilo").addEventListener("click", () => {
    hiloActual = `conv-${Date.now()}`;
    alertaAprobacion.classList.add("d-none");
    chatMensajes.innerHTML = "";
    agregarBurbuja("asistente", "Nueva conversación iniciada. ¿En qué podemos atenderte?");
    cargarHilos();
  });

  formChat.addEventListener("submit", async (e) => {
    e.preventDefault();
    const mensaje = inputMensaje.value.trim();
    if (!mensaje) return;

    agregarBurbuja("usuario", mensaje);
    inputMensaje.value = "";
    const btn = document.getElementById("btn-enviar");
    btn.disabled = true;

    try {
      const clienteId = (inputCliente.value || "Cliente web").trim().toLowerCase().replaceAll(/\s+/g, "-");
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mensaje, thread_id: hiloActual, cliente_id: clienteId }),
      });
      const data = await res.json();
      agregarBurbuja("asistente", data.respuesta || "No se recibió respuesta.", data.acciones_amigables || []);
      if (data.esperando_aprobacion) {
        alertaAprobacion.classList.remove("d-none");
        mostrarToast("Pedido registrado y enviado a revisión en sucursal.", "warning");
      }
      await cargarHilos();
      await cargarPedidos();
    } catch {
      mostrarToast("No se pudo enviar el mensaje. Intenta de nuevo.", "danger");
    } finally {
      btn.disabled = false;
      inputMensaje.focus();
    }
  });

  function badgeEstado(estado) {
    const mapa = {
      PENDIENTE: "warning",
      CONFIRMADO: "success",
      RECHAZADO: "danger",
      CANCELADO: "secondary",
    };
    const cls = mapa[estado] || "secondary";
    return `<span class="badge text-bg-${cls}">${escapeHtml(estado)}</span>`;
  }

  async function cargarPedidos() {
    const res = await fetch("/api/pedidos");
    if (!res.ok) return;
    const data = await res.json();
    const pedidos = data.pedidos || [];
    const pendientes = pedidos.filter((p) => p.estado === "PENDIENTE").length;

    if (pendientes > 0) {
      badgePendientes.textContent = String(pendientes);
      badgePendientes.classList.remove("d-none");
    } else {
      badgePendientes.classList.add("d-none");
    }

    const filas = pedidos.map((p) => [
      p.id,
      escapeHtml(p.cliente_nombre),
      escapeHtml(p.tipo_entrega),
      `$${Number(p.total).toFixed(2)}`,
      badgeEstado(p.estado),
      escapeHtml((p.creado_en || "").replace("T", " ")),
      `<button class="btn btn-sm btn-outline-primary ver-pedido" data-id="${p.id}">Ver</button>`,
    ]);

    if (!tablaPedidos) {
      tablaPedidos = new DataTable("#tabla-pedidos", {
        data: filas,
        language: { url: DT_ES_MX },
        order: [[0, "desc"]],
        layout: {
          topStart: {
            buttons: [
              { extend: "csvHtml5", text: "Exportar CSV", className: "btn btn-sm btn-outline-secondary" },
            ],
          },
        },
      });
    } else {
      tablaPedidos.clear();
      tablaPedidos.rows.add(filas);
      tablaPedidos.draw();
    }

    document.querySelectorAll(".ver-pedido").forEach((btn) => {
      btn.addEventListener("click", () => abrirModalPedido(Number(btn.dataset.id)));
    });
  }

  async function abrirModalPedido(id) {
    const res = await fetch(`/api/pedidos/${id}`);
    if (!res.ok) return;
    const { pedido } = await res.json();
    pedidoSeleccionadoId = pedido.id;

    document.getElementById("modal-pedido-titulo").textContent = `Pedido #${pedido.id} — ${pedido.cliente_nombre}`;
    const listaItems = (pedido.items || [])
      .map((i) => `<li>${i.cantidad}x ${escapeHtml(i.nombre)} — $${Number(i.subtotal).toFixed(2)}</li>`)
      .join("");

    document.getElementById("modal-pedido-cuerpo").innerHTML = `
      <p><strong>Estado:</strong> ${badgeEstado(pedido.estado)}</p>
      <p><strong>Entrega:</strong> ${escapeHtml(pedido.tipo_entrega)} (${escapeHtml(pedido.direccion)})</p>
      <p><strong>Notas:</strong> ${escapeHtml(pedido.notas || "Sin notas")}</p>
      <ul>${listaItems}</ul>
      <h5 class="text-end">Total: $${Number(pedido.total).toFixed(2)} MXN</h5>`;

    const esPendiente = pedido.estado === "PENDIENTE";
    document.getElementById("btn-modal-aprobar").disabled = !esPendiente;
    document.getElementById("btn-modal-rechazar").disabled = !esPendiente;
    document.getElementById("input-motivo-decision").value = "";
    modalPedido.show();
  }

  async function decidirPedido(accion) {
    if (!pedidoSeleccionadoId) return;
    const motivo = document.getElementById("input-motivo-decision").value.trim();
    const res = await fetch(`/api/pedidos/${pedidoSeleccionadoId}/${accion}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ motivo }),
    });
    if (res.ok) {
      modalPedido.hide();
      alertaAprobacion.classList.add("d-none");
      mostrarToast(accion === "aprobar" ? "Pedido confirmado correctamente." : "Pedido rechazado.", accion === "aprobar" ? "success" : "secondary");
      await cargarPedidos();
      await seleccionarHilo(hiloActual);
    } else {
      mostrarToast("No se pudo actualizar el pedido.", "danger");
    }
  }

  document.getElementById("btn-modal-aprobar").addEventListener("click", () => decidirPedido("aprobar"));
  document.getElementById("btn-modal-rechazar").addEventListener("click", () => decidirPedido("rechazar"));
  document.getElementById("btn-refrescar-pedidos").addEventListener("click", cargarPedidos);
  document.getElementById("tab-pedidos-btn").addEventListener("shown.bs.tab", cargarPedidos);

  cargarHilos();
  cargarPedidos();
})();
