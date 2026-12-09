// Suggestions affect the palette only, and become part of the editor on selection.
(function () {
  const app = window.QRApp || (window.QRApp = {});
  const intents = ["balanced", "foreground", "secondary", "background"];

  function createPaletteSuggestions({ colorUtils, translate, onApply, onSurfaceChange }) {
    const root = document.querySelector("[data-palette-suggestions]");
    const trigger = root.querySelector("#palette-suggest");
    const choices = root.querySelector("#palette-choices");
    const status = root.querySelector(".palette-status");
    const destination = root.querySelector(".palette-destination");
    const surface = root.querySelector("#palette-surface");
    const undo = root.querySelector("#palette-undo");
    let currentKey;
    let request = null;
    let suggestions = null;
    let previous = null;
    let message = "";

    function render() {
      const current = colorUtils.palette();
      trigger.hidden = !colorUtils.hasLowContrast(current);
      destination.hidden = !current?.transparent;
      undo.hidden = !previous;
      choices.hidden = !suggestions;
      root.hidden = trigger.hidden && destination.hidden && undo.hidden && !message;
      trigger.setAttribute("aria-expanded", String(!choices.hidden));
      trigger.setAttribute("aria-disabled", String(Boolean(request)));
      status.textContent = message ? translate(message) : "";

      choices.replaceChildren(...intents.filter(intent => suggestions?.[intent]).map(intent => {
        const colors = suggestions[intent];
        const button = document.createElement("button");
        button.type = "button";
        button.className = "secondary-button palette-choice";
        const label = document.createElement("span");
        label.textContent = translate("palette." + intent);
        const swatches = document.createElement("span");
        swatches.className = "palette-swatches";
        swatches.setAttribute("role", "img");
        swatches.setAttribute("aria-label", colors.join(", "));
        for (const color of colors) {
          const swatch = document.createElement("span");
          swatch.className = "summary-swatch";
          swatch.style.backgroundColor = color;
          swatch.title = color;
          swatches.append(swatch);
        }
        button.append(label, swatches);
        button.addEventListener("click", () => apply(colors, current));
        return button;
      }));
    }

    function refresh(force = false) {
      const key = JSON.stringify(colorUtils.palette());
      if (key === currentKey && !force) {
        return;
      }
      if (key !== currentKey) {
        currentKey = key;
        request?.abort();
        request = null;
        suggestions = null;
        previous = null;
        message = "";
      }
      render();
    }

    function apply(colors, current, restoring = false) {
      const keys = current.transparent ? current.keys.slice(0, -1) : current.keys;
      for (const [index, key] of keys.entries()) {
        const [picker, hex] = colorUtils.fields[key];
        hex.value = colors[index];
        colorUtils.syncPickerFromHex(picker, hex);
      }
      currentKey = JSON.stringify(colorUtils.palette());
      previous = restoring ? null : current;
      suggestions = null;
      message = restoring ? "palette.restored" : "palette.applied";
      onApply();
      render();
      (restoring ? trigger : undo).focus();
    }

    trigger.addEventListener("click", async () => {
      if (request) {
        return;
      }
      if (suggestions) {
        suggestions = null;
        message = "";
        render();
        return;
      }
      const current = colorUtils.palette();
      if (!colorUtils.hasLowContrast(current)) {
        return;
      }

      const controller = new AbortController();
      request = controller;
      message = "palette.loading";
      render();
      try {
        const response = await fetch(root.dataset.url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ colors: current.colors, transparent: current.transparent }),
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error("Palette suggestion failed");
        }
        const result = await response.json();
        if (request === controller) {
          suggestions = Object.keys(result).length ? result : null;
          message = suggestions ? "" : "palette.empty";
        }
      } catch {
        if (request === controller) {
          message = "palette.error";
        }
      } finally {
        if (request === controller) {
          request = null;
          render();
        }
      }
    });

    surface.addEventListener("change", () => {
      onSurfaceChange();
      refresh();
    });
    undo.addEventListener("click", () => {
      if (previous) {
        apply(previous.colors, previous, true);
      }
    });

    return { refresh };
  }

  app.createPaletteSuggestions = createPaletteSuggestions;
}());
