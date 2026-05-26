/**
 * Selector con búsqueda y filtro (API o lista estática en data-static-items).
 */
(function (global) {
  function parseJsonAttr(el, attr, fallback) {
    var raw = el.getAttribute(attr);
    if (!raw) return fallback;
    try {
      return JSON.parse(raw);
    } catch (e) {
      return fallback;
    }
  }

  function ArmePicker(root) {
    this.root = root;
    this.name = root.getAttribute("data-name");
    this.required = root.getAttribute("data-required") === "true";
    this.allowEmpty = root.getAttribute("data-allow-empty") === "true";
    this.emptyLabel = root.getAttribute("data-empty-label") || "— Sin selección —";
    this.apiUrl = root.getAttribute("data-api") || "";
    this.staticItems = parseJsonAttr(root, "data-static-items", []);
    this.minChars = parseInt(root.getAttribute("data-min-chars") || "2", 10);
    this.idKey = root.getAttribute("data-id-key") || "id";

    this.hidden = root.querySelector('input[type="hidden"]');
    this.input = root.querySelector(".arme-picker-search");
    this.results = root.querySelector(".arme-picker-results");
    this.selected = root.querySelector(".arme-picker-selected");
    this.selectedLabel = root.querySelector(".arme-picker-selected-label");
    this.ayuda = root.querySelector(".arme-picker-ayuda");
    this.btnClear = root.querySelector(".arme-picker-clear");
    this.btnEmpty = root.querySelector(".arme-picker-empty");
    this.debounceTimer = null;
    this.abortCtrl = null;

    var self = this;
    if (this.btnClear) {
      this.btnClear.addEventListener("click", function () {
        self.clearSelection(true);
      });
    }
    if (this.btnEmpty) {
      this.btnEmpty.addEventListener("click", function () {
        self.selectEmpty();
      });
    }
    this.input.addEventListener("input", function () {
      clearTimeout(self.debounceTimer);
      self.debounceTimer = setTimeout(function () {
        self.search();
      }, 300);
    });

    var initId = root.getAttribute("data-initial-id");
    var initLabel = root.getAttribute("data-initial-label");
    if (initId && initLabel) {
      this.applySelection(initId, initLabel, false);
    } else if (this.required) {
      this.clearSelection(false);
    } else {
      this.clearSelection(false);
    }
  }

  ArmePicker.prototype.setAyuda = function (text) {
    if (this.ayuda) this.ayuda.textContent = text;
  };

  ArmePicker.prototype.clearSelection = function (focusInput) {
    this.hidden.value = "";
    this.selected.classList.add("d-none");
    this.input.classList.remove("d-none");
    this.input.disabled = false;
    this.results.classList.add("d-none");
    this.results.innerHTML = "";
    if (focusInput) {
      this.input.focus();
      this.setAyuda("Escriba para buscar y filtrar.");
    }
  };

  ArmePicker.prototype.selectEmpty = function () {
    this.hidden.value = "";
    this.selectedLabel.textContent = this.emptyLabel;
    this.selected.classList.remove("d-none");
    this.input.classList.add("d-none");
    this.results.classList.add("d-none");
    this.results.innerHTML = "";
    this.setAyuda("Opción vacía seleccionada.");
  };

  ArmePicker.prototype.applySelection = function (id, label, hideInput) {
    this.hidden.value = String(id);
    this.selectedLabel.textContent = label;
    this.selected.classList.remove("d-none");
    if (hideInput !== false) {
      this.input.classList.add("d-none");
    }
    this.results.classList.add("d-none");
    this.results.innerHTML = "";
    this.setAyuda("Seleccionado.");
  };

  ArmePicker.prototype.filterStatic = function (q) {
    var tokens = q.toLowerCase().split(/\s+/).filter(Boolean);
    if (!tokens.length) return [];
    return this.staticItems.filter(function (item) {
      var label = (item.label || "").toLowerCase();
      return tokens.every(function (t) {
        return label.indexOf(t) !== -1;
      });
    });
  };

  ArmePicker.prototype.renderResults = function (items) {
    var self = this;
    this.results.innerHTML = "";
    if (!items.length) {
      this.results.innerHTML =
        '<div class="list-group-item text-muted small">Sin coincidencias.</div>';
      this.results.classList.remove("d-none");
      return;
    }
    items.forEach(function (item) {
      var id = item[self.idKey] != null ? item[self.idKey] : item.id;
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "list-group-item list-group-item-action";
      btn.textContent = item.label;
      btn.addEventListener("click", function () {
        self.applySelection(id, item.label);
      });
      self.results.appendChild(btn);
    });
    this.results.classList.remove("d-none");
  };

  ArmePicker.prototype.search = function () {
    var q = this.input.value.trim();
    if (this.staticItems.length) {
      if (q.length < 1) {
        this.results.classList.add("d-none");
        this.setAyuda("Escriba para filtrar la lista.");
        return;
      }
      var filtered = this.filterStatic(q);
      this.setAyuda(
        filtered.length
          ? "Seleccione un registro."
          : "Sin coincidencias."
      );
      this.renderResults(
        filtered.map(function (it) {
          var o = { label: it.label };
          o.id = it.id;
          return o;
        })
      );
      return;
    }

    if (q.length < this.minChars) {
      this.results.classList.add("d-none");
      this.setAyuda("Escriba al menos " + this.minChars + " caracteres.");
      return;
    }
    var self = this;
    this.setAyuda("Buscando…");
    if (this.abortCtrl) this.abortCtrl.abort();
    this.abortCtrl = new AbortController();
    fetch(this.apiUrl + "?q=" + encodeURIComponent(q) + "&limit=40", {
      signal: this.abortCtrl.signal,
    })
      .then(function (r) {
        return r.json();
      })
      .then(function (data) {
        if (data.error) {
          self.setAyuda("Error: " + data.error);
          return;
        }
        var items = (data.items || []).map(function (it) {
          var o = { label: it.label };
          o[self.idKey] = it[self.idKey] != null ? it[self.idKey] : it.id_propietario;
          return o;
        });
        self.setAyuda(
          items.length ? "Seleccione un registro." : "Sin coincidencias."
        );
        self.renderResults(items);
      })
      .catch(function (err) {
        if (err.name !== "AbortError") {
          self.setAyuda("Error al buscar.");
        }
      });
  };

  ArmePicker.prototype.validate = function () {
    if (this.required && !this.hidden.value) {
      this.setAyuda("Este campo es obligatorio.");
      this.input.classList.remove("d-none");
      this.input.focus();
      return false;
    }
    return true;
  };

  global.initArmePickers = function (container) {
    var root = container || document;
    var pickers = [];
    root.querySelectorAll(".arme-picker").forEach(function (el) {
      pickers.push(new ArmePicker(el));
    });
    return pickers;
  };
})(window);
