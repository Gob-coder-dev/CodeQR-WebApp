// Color normalization, picker/hex sync, and palette checks.
(function () {
  const app = window.QRApp || (window.QRApp = {});
  const hexColorPattern = /^#[0-9a-fA-F]{6}$/;
  const linearChannel = Array.from({ length: 256 }, (_, value) => {
    const channel = value / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  const rgb = color => [1, 3, 5].map(offset => parseInt(color.slice(offset, offset + 2), 16));

  function createColorUtils({ elements }) {
    const fields = {
      foregroundColor: [elements.foregroundColorField, elements.foregroundHexField, "validation.foregroundHex"],
      foregroundColor2: [elements.foregroundColor2Field, elements.foregroundHex2Field, "validation.secondaryHex"],
      backgroundColor: [elements.backgroundColorField, elements.backgroundHexField, "validation.backgroundHex"],
      frameColor: [elements.frameColorField, elements.frameHexField, "backend.invalidFrameColor"],
    };
    const colorControls = new Set(Object.values(fields).flatMap(([picker, hex]) => [picker, hex]));

    function normalizeHexColor(value) {
      const trimmedValue = (value || "").trim();
      const prefixedValue = trimmedValue.startsWith("#") ? trimmedValue : `#${trimmedValue}`;

      return hexColorPattern.test(prefixedValue) ? prefixedValue.toUpperCase() : null;
    }

    function usesGradientColor() {
      return elements.colorModeField.value !== "solid";
    }

    function readColor(picker, hex) {
      return normalizeHexColor(hex.value || picker.value);
    }

    function foregroundColors() {
      const colors = [readColor(elements.foregroundColorField, elements.foregroundHexField)];
      if (usesGradientColor()) {
        colors.push(readColor(elements.foregroundColor2Field, elements.foregroundHex2Field));
      }
      return colors.filter(Boolean);
    }

    function luminance(channels) {
      const [red, green, blue] = channels.map(channel => linearChannel[channel]);
      return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
    }

    function contrastingInk(color) {
      const midpoint = luminance(rgb(color)) + 0.05;
      return 1.05 / midpoint >= midpoint / 0.05 ? "#FFFFFF" : "#000000";
    }

    function palette() {
      const transparent = elements.backgroundColorField.disabled;
      const keys = usesGradientColor()
        ? ["foregroundColor", "foregroundColor2", "backgroundColor"]
        : ["foregroundColor", "backgroundColor"];
      const colors = keys.map(key => readColor(...fields[key]));
      if (transparent) {
        colors[colors.length - 1] = document.querySelector("#palette-surface").value.toUpperCase();
      }
      return colors.every(Boolean) ? { colors, keys, transparent } : null;
    }

    function hasLowContrast(current = palette()) {
      if (!current) {
        return false;
      }
      const channels = current.colors.map(rgb);
      const background = luminance(channels.pop()) + 0.05;
      const insufficient = color => {
        const light = luminance(color) + 0.05;
        return Math.max(light, background) / Math.min(light, background) < 3;
      };
      if (channels.some(insufficient)) {
        return true;
      }
      if (channels.length === 2) {
        const [start, end] = channels;
        for (let step = 1; step < 255; step++) {
          if (insufficient(start.map((value, index) => Math.floor((value * (255 - step) + end[index] * step) / 255)))) {
            return true;
          }
        }
      }
      return false;
    }

    function currentColorValues() {
      const colors = foregroundColors();
      if (!elements.backgroundColorField.disabled) {
        colors.push(readColor(elements.backgroundColorField, elements.backgroundHexField));
      }

      return colors.filter(Boolean);
    }

    function hasFrenchPalette() {
      const colors = currentColorValues();
      const hasWhite = colors.includes("#FFFFFF");
      const hasRed = colors.some((color) => ["#FF0000", "#EF4135"].includes(color));
      const hasBlue = colors.some((color) => ["#0000FF", "#0055A4"].includes(color));

      return hasWhite && hasRed && hasBlue;
    }

    function foregroundMatchesBackground() {
      if (elements.backgroundColorField.disabled) {
        return false;
      }

      const foreground = readColor(elements.foregroundColorField, elements.foregroundHexField);
      return foreground !== null && foreground === readColor(elements.backgroundColorField, elements.backgroundHexField);
    }

    function isColorControl(control) {
      return colorControls.has(control);
    }

    function syncHexFromPicker(colorField, hexField) {
      hexField.value = colorField.value.toUpperCase();
    }

    function syncPickerFromHex(colorField, hexField) {
      const normalizedValue = normalizeHexColor(hexField.value);
      if (!normalizedValue) {
        return false;
      }

      colorField.value = normalizedValue.toLowerCase();
      hexField.value = normalizedValue;
      return true;
    }

    return {
      contrastingInk,
      fields,
      foregroundMatchesBackground,
      hasFrenchPalette,
      hasLowContrast,
      isColorControl,
      normalizeHexColor,
      palette,
      syncHexFromPicker,
      syncPickerFromHex,
      usesGradientColor,
    };
  }

  app.createColorUtils = createColorUtils;
}());
