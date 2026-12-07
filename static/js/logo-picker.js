// Presets become ordinary PNG files so they use the same export and saved-style pipeline as uploads.
(function () {
  const app = window.QRApp || (window.QRApp = {});
  const pageSize = 48;
  const presetFilename = /^qr-icon-([a-z_]+)(?:-([0-9a-f]{6}))?\.png$/;

  function searchKey(text) {
    return text.toLowerCase().normalize("NFD").replace(/\p{Diacritic}/gu, "")
      .replaceAll("œ", "oe").replaceAll("\uFE0F", "");
  }

  async function rasterLogo(url, name, inset) {
    const image = new Image();
    image.src = url;
    await image.decode();
    const canvas = document.createElement("canvas");
    const size = 256;
    canvas.width = canvas.height = size;
    const context = canvas.getContext("2d");
    // Keep the padding opaque so the QR renderer retains it when trimming transparent pixels.
    context.fillStyle = "#fff";
    context.fillRect(0, 0, size, size);
    const artworkSize = size - 2 * inset;
    context.drawImage(image, inset, inset, artworkSize, artworkSize);
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob) {
      throw new Error("Cannot encode logo image");
    }
    return new File([blob], name, { type: blob.type });
  }

  async function recolorPreset(url, background, ink) {
    const response = await fetch(url);
    if (!response.ok) {
      throw new Error("Cannot load logo artwork");
    }
    const svg = new DOMParser().parseFromString(await response.text(), "image/svg+xml").documentElement;
    svg.querySelectorAll("[data-logo-accent]").forEach((accent) => accent.remove());
    svg.querySelector("rect").setAttribute("fill", background);
    for (const attribute of ["fill", "stroke"]) {
      svg.querySelectorAll(`g [${attribute}]:not([${attribute}="none"])`).forEach((part) => {
        part.setAttribute(attribute, ink);
      });
    }
    const markup = new XMLSerializer().serializeToString(svg);
    return URL.createObjectURL(new Blob([markup], { type: "image/svg+xml" }));
  }

  function createLogoPicker({ i18n, colorUtils, onSelect }) {
    const { translate } = i18n;
    const icons = Array.from(document.querySelectorAll("[data-logo-icon]"));
    const selected = document.querySelector("#selected-logo");
    const selectedImage = selected.querySelector("img");
    const selectedName = selected.querySelector("#saved-logo-name");
    const status = document.querySelector("#logo-picker-status");
    const colorOptions = document.querySelector("#logo-color-options");
    const colorMode = colorOptions.querySelector("#logo-color-mode");
    const solidColor = colorOptions.querySelector("#logo-solid-color");
    const colorPicker = solidColor.querySelector("#logo-color");
    const colorHex = solidColor.querySelector("#logo-color-hex");
    const openButton = document.querySelector("#open-emoji-picker");
    const dialog = document.querySelector("#emoji-picker");
    const search = dialog.querySelector("#emoji-search");
    const group = dialog.querySelector("#emoji-group");
    const results = dialog.querySelector("#emoji-results");
    const emojiStatus = dialog.querySelector("#emoji-status");
    const selectionStatus = dialog.querySelector("#emoji-selection-status");
    const previous = dialog.querySelector("#emoji-previous");
    const next = dialog.querySelector("#emoji-next");
    const catalogs = new Map();
    let activeFile = null;
    let activeIcon = null;
    let previewUrl = "";
    let selectionRequest = 0;
    let emojis = [];
    let page = 0;

    function cancelSelection() {
      selectionRequest += 1;
      status.textContent = "";
    }

    function updateSelection(file, fromUpload) {
      const changed = file !== activeFile;
      if (changed) {
        cancelSelection();
        if (previewUrl) {
          URL.revokeObjectURL(previewUrl);
        }
        activeFile = file;
        previewUrl = file ? URL.createObjectURL(file) : "";
        if (previewUrl) {
          selectedImage.src = previewUrl;
        } else {
          selectedImage.removeAttribute("src");
        }
        selected.hidden = !file;
      }

      const name = file && !fromUpload ? file.name : "";
      const preset = presetFilename.exec(name);
      activeIcon = icons.find((button) => button.dataset.logoIcon === preset?.[1]) ?? null;
      colorOptions.hidden = !activeIcon;
      if (changed) {
        const color = preset?.[2];
        colorMode.value = color ? "solid" : "original";
        solidColor.hidden = !color;
        if (!color || colorPicker.value !== `#${color}`) {
          colorHex.value = color ? `#${color}` : colorPicker.defaultValue;
          colorUtils.syncPickerFromHex(colorPicker, colorHex);
          colorHex.removeAttribute("aria-invalid");
        }
      }
      for (const button of icons) {
        button.setAttribute("aria-pressed", String(button === activeIcon));
      }
      const emoji = /^qr-emoji-([0-9a-f]{2,6}(?:-[0-9a-f]{2,6})*)\.png$/.exec(name);
      if (activeIcon) {
        selectedName.textContent = translate(`logo.icon.${activeIcon.dataset.logoIcon}`);
      } else if (emoji) {
        const codepoints = emoji[1].split("-").map((part) => parseInt(part, 16));
        if (codepoints.every((value) => value <= 0x10ffff)) {
          selectedName.textContent = translate("logo.selectedEmoji", { emoji: String.fromCodePoint(...codepoints) });
        }
      }
    }

    async function selectLogo(url, name, { fromDialog = false, color = null } = {}) {
      const request = ++selectionRequest;
      const message = fromDialog ? selectionStatus : status;
      message.textContent = translate("logo.loading");
      let tintedUrl;
      try {
        if (color) {
          tintedUrl = await recolorPreset(url, color, colorUtils.contrastingInk(color));
        }
        const file = await rasterLogo(tintedUrl ?? url, name, fromDialog ? 24 : 12);
        if (request === selectionRequest && (!fromDialog || dialog.open)) {
          onSelect(file);
          message.textContent = "";
          if (fromDialog) {
            dialog.close();
          }
        }
      } catch {
        if (request === selectionRequest) {
          message.textContent = translate("logo.loadError");
        }
      } finally {
        if (tintedUrl) {
          URL.revokeObjectURL(tintedUrl);
        }
      }
    }

    function selectPreset(button) {
      const color = colorMode.value === "solid" ? colorPicker.value : null;
      const suffix = color ? `-${color.slice(1)}` : "";
      selectLogo(button.querySelector("img").src, `qr-icon-${button.dataset.logoIcon}${suffix}.png`, { color });
    }

    function renderEmojis() {
      const tokens = searchKey(search.value.trim()).split(/\s+/).filter(Boolean);
      const matches = emojis.filter(({ category, keywords }) =>
        (!group.value || group.value === category) && tokens.every((token) => keywords.includes(token)));
      const start = page * pageSize;
      const buttons = matches.slice(start, start + pageSize).map(({ key, label }) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "logo-tile";
        button.title = label;
        button.setAttribute("aria-label", label);
        const image = document.createElement("img");
        image.src = dialog.dataset.artworkUrl.replace("EMOJI_KEY", key);
        image.width = image.height = 24;
        image.loading = "lazy";
        image.alt = "";
        button.append(image);
        button.addEventListener("click", () => selectLogo(image.src, `qr-emoji-${key}.png`, { fromDialog: true }));
        return button;
      });

      results.replaceChildren(...buttons);
      previous.disabled = page === 0;
      next.disabled = start + pageSize >= matches.length;
      emojiStatus.textContent = matches.length
        ? translate("logo.results", { first: start + 1, last: start + buttons.length, total: matches.length })
        : translate("logo.noResults");
    }

    async function loadEmojis() {
      const language = document.documentElement.lang;
      if (!catalogs.has(language)) {
        const catalog = fetch(`${dialog.dataset.catalogRoot}emoji-${language}.json`).then(async (response) => {
          if (!response.ok) {
            throw new Error("Cannot load emoji catalog");
          }
          const rows = await response.json();
          return rows.map(([key, emoji, label, category, tags]) => ({
            key, label, category: String(category), keywords: searchKey(`${emoji} ${label} ${tags}`),
          }));
        });
        catalogs.set(language, catalog);
      }
      try {
        emojis = await catalogs.get(language);
        page = 0;
        if (dialog.open) {
          renderEmojis();
        }
      } catch {
        catalogs.delete(language);
        emojiStatus.textContent = translate("logo.loadError");
      }
    }

    for (const button of icons) {
      button.addEventListener("click", () => selectPreset(button));
    }
    colorMode.addEventListener("change", () => {
      solidColor.hidden = colorMode.value !== "solid";
      selectPreset(activeIcon);
    });
    colorPicker.addEventListener("input", cancelSelection);
    colorHex.addEventListener("input", cancelSelection);
    colorPicker.addEventListener("change", () => {
      colorUtils.syncHexFromPicker(colorPicker, colorHex);
      colorHex.removeAttribute("aria-invalid");
      selectPreset(activeIcon);
    });
    colorHex.addEventListener("change", () => {
      if (!colorUtils.syncPickerFromHex(colorPicker, colorHex)) {
        colorHex.setAttribute("aria-invalid", "true");
        status.textContent = translate("logo.invalidColor");
        return;
      }
      colorHex.removeAttribute("aria-invalid");
      selectPreset(activeIcon);
    });
    colorHex.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        colorHex.blur();
      }
    });
    openButton.addEventListener("click", () => {
      cancelSelection();
      selectionStatus.textContent = "";
      if (!catalogs.has(document.documentElement.lang)) {
        emojis = [];
        results.replaceChildren();
        previous.disabled = next.disabled = true;
        emojiStatus.textContent = translate("logo.loading");
      }
      dialog.showModal();
      loadEmojis();
    });
    dialog.addEventListener("close", cancelSelection);
    search.addEventListener("keydown", (event) => {
      // Chromium otherwise clears the search field instead of dismissing the dialog.
      if (event.key === "Escape" && !event.isComposing) {
        event.preventDefault();
        dialog.close();
      }
    });
    for (const filter of [search, group]) {
      filter.addEventListener(filter === search ? "input" : "change", () => {
        if (emojis.length) {
          page = 0;
          renderEmojis();
        }
      });
    }
    for (const [button, step] of [[previous, -1], [next, 1]]) {
      button.addEventListener("click", () => {
        page += step;
        renderEmojis();
        if (button.disabled) {
          (step === 1 ? previous : next).focus();
        }
      });
    }

    return { cancelSelection, updateSelection };
  }

  app.createLogoPicker = createLogoPicker;
}());
