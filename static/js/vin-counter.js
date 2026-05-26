/**
 * Mini contador VIN (17) dentro del propio campo. Sin dependencias.
 */
(function () {
    "use strict";

    var MAX = 17;

    function sync(input) {
        var wrap = input.closest("[data-vin-counter]");
        if (!wrap) return;

        var numEl = wrap.querySelector("[data-vin-counter-num]");
        if (!numEl) return;

        var raw = input.value;
        var lenBefore = raw.length;
        var over = lenBefore > MAX;

        if (over) {
            input.value = raw.slice(0, MAX);
        }

        var n = input.value.length;
        var displayCount = over ? lenBefore : n;

        numEl.textContent = String(displayCount);

        numEl.classList.remove("text-success", "text-danger", "vin-counter-inline-num-muted");
        wrap.classList.remove("vin-counter--ok", "vin-counter--bad");

        if (over || displayCount > MAX) {
            numEl.classList.add("text-danger");
            wrap.classList.add("vin-counter--bad");
        } else if (n === MAX) {
            numEl.classList.add("text-success");
            wrap.classList.add("vin-counter--ok");
        } else {
            numEl.classList.add("vin-counter-inline-num-muted");
        }
    }

    function bind(input) {
        input.setAttribute("maxlength", String(MAX));
        input.addEventListener("input", function () {
            sync(input);
        });
        input.addEventListener("paste", function () {
            setTimeout(function () {
                sync(input);
            }, 0);
        });
        sync(input);
    }

    function init() {
        document.querySelectorAll('[data-vin-counter] input[name="vin"]').forEach(bind);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", init);
    } else {
        init();
    }
})();
