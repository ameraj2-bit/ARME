(function () {
    var script = document.currentScript;
    var buscarUrl = script && script.getAttribute("data-buscar-url");
    if (!buscarUrl) return;

    var hidden = document.getElementById("evreg-id-propietario");
    var input = document.getElementById("evreg-propietario-buscar");
    var lista = document.getElementById("evreg-propietario-lista");
    var hint = document.getElementById("evreg-propietario-hint");
    var chip = document.getElementById("evreg-propietario-chip");
    var chipTexto = document.getElementById("evreg-propietario-chip-texto");
    var btnQuitar = document.getElementById("evreg-propietario-quitar");
    var jsonEl = document.getElementById("evreg-propietario-inicial");

    if (!hidden || !input || !lista) return;

    var debounceMs = 320;
    var timer = null;
    var abortCtl = null;
    var itemActivoIdx = -1;

    function rotulo(item) {
        var ap = item.apellidos || "";
        var nom = item.nombres || "";
        var cd = item.cedula ? " · " + item.cedula : "";
        return ap + ", " + nom + cd;
    }

    function mostrarSeleccion(item) {
        if (!item || !item.id_propietario) {
            ocultarSeleccion();
            return;
        }
        hidden.value = String(item.id_propietario);
        chipTexto.textContent = rotulo(item);
        chip.classList.remove("d-none");
        input.value = "";
        if (hint) hint.classList.add("d-none");
        input.placeholder = "Cambiar propietario: buscar de nuevo…";
        cerrarLista();
    }

    function ocultarSeleccion() {
        hidden.value = "";
        chip.classList.add("d-none");
        chipTexto.textContent = "";
        input.placeholder = "Buscar por apellidos, nombre o cédula…";
        cerrarLista();
    }

    function cerrarLista() {
        lista.innerHTML = "";
        lista.classList.add("d-none");
        lista.classList.remove("show");
        itemActivoIdx = -1;
        input.setAttribute("aria-expanded", "false");
    }

    function abrirLista() {
        lista.classList.remove("d-none");
        input.setAttribute("aria-expanded", "true");
    }

    function destacarOpcion(indicesLength) {
        var opts = lista.querySelectorAll('[role="option"]');
        for (var i = 0; i < opts.length; i++) {
            opts[i].classList.toggle("active", i === itemActivoIdx && indicesLength > 0);
            opts[i].setAttribute("aria-selected", String(i === itemActivoIdx));
        }
    }

    function renderResultados(rows) {
        lista.innerHTML = "";
        itemActivoIdx = rows.length ? 0 : -1;

        if (!rows.length) {
            var sin = document.createElement("div");
            sin.className = "list-group-item list-group-item-light small text-muted";
            sin.textContent = "No se encontraron propietarios con ese criterio.";
            lista.appendChild(sin);
            abrirLista();
            return;
        }

        rows.forEach(function (r, idx) {
            var btn = document.createElement("button");
            btn.type = "button";
            btn.role = "option";
            btn.className = "list-group-item list-group-item-action py-2 text-start small";
            btn.setAttribute(
                "data-evreg-prop",
                JSON.stringify({
                    id_propietario: r.id_propietario,
                    nombres: r.nombres,
                    apellidos: r.apellidos,
                    cedula: r.cedula,
                })
            );
            btn.textContent = rotulo(r);
            btn.id = "evreg-propietario-opt-" + idx;
            btn.addEventListener("mousedown", function (e) {
                e.preventDefault();
            });
            btn.addEventListener("click", function () {
                var data = JSON.parse(btn.getAttribute("data-evreg-prop") || "{}");
                mostrarSeleccion(data);
                input.blur();
            });
            lista.appendChild(btn);
        });
        destacarOpcion(rows.length);
        abrirLista();
    }

    function fetchSugerencias(q) {
        if (abortCtl) abortCtl.abort();
        abortCtl = new AbortController();
        var sep = buscarUrl.indexOf("?") >= 0 ? "&" : "?";
        fetch(buscarUrl + sep + "q=" + encodeURIComponent(q), {
            signal: abortCtl.signal,
            headers: { Accept: "application/json" },
        })
            .then(function (res) {
                if (!res.ok) throw new Error("HTTP " + res.status);
                return res.json();
            })
            .then(function (data) {
                if (!data.results) {
                    cerrarLista();
                    return;
                }
                renderResultados(data.results);
            })
            .catch(function (err) {
                if (err.name === "AbortError") return;
                cerrarLista();
                console.error("Buscar propietarios:", err);
            });
    }

    function programaBusqueda() {
        clearTimeout(timer);
        var raw = input.value.trim();
        if (raw.length < 2) {
            hint.classList.remove("d-none");
            cerrarLista();
            return;
        }
        hint.classList.add("d-none");
        timer = setTimeout(function () {
            fetchSugerencias(raw);
        }, debounceMs);
    }

    try {
        if (jsonEl && jsonEl.textContent.trim()) {
            var inicial = JSON.parse(jsonEl.textContent);
            if (inicial && inicial.id_propietario) mostrarSeleccion(inicial);
        }
    } catch (e) {
        /* inicial inválido: ignorar */
    }

    input.addEventListener("input", programaBusqueda);
    input.addEventListener("focus", function () {
        if (input.value.trim().length < 2) hint.classList.remove("d-none");
    });

    input.addEventListener("keydown", function (e) {
        var opciones = lista.querySelectorAll('[role="option"]');
        if (!opciones.length) return;

        if (e.key === "ArrowDown") {
            e.preventDefault();
            itemActivoIdx = (itemActivoIdx + 1) % opciones.length;
            destacarOpcion(opciones.length);
            opciones[itemActivoIdx].scrollIntoView({ block: "nearest" });
        } else if (e.key === "ArrowUp") {
            e.preventDefault();
            itemActivoIdx =
                itemActivoIdx <= 0 ? opciones.length - 1 : itemActivoIdx - 1;
            destacarOpcion(opciones.length);
            opciones[itemActivoIdx].scrollIntoView({ block: "nearest" });
        } else if (e.key === "Enter" && itemActivoIdx >= 0) {
            e.preventDefault();
            opciones[itemActivoIdx].click();
        } else if (e.key === "Escape") {
            cerrarLista();
        }
    });

    btnQuitar.addEventListener("click", ocultarSeleccion);

    document.addEventListener("click", function (ev) {
        var root = document.getElementById("evreg-propietario-selector");
        if (root && !root.contains(ev.target)) cerrarLista();
    });

    if (hint && input.value.trim().length >= 2) hint.classList.add("d-none");
})();
