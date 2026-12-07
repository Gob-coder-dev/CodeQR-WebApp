// Color normalization, picker/hex sync, and palette checks.
(function () {
  const app = window.QRApp || (window.QRApp = {});
  const hexColorPattern = /^#[0-9a-fA-F]{6}$/;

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

    function luminance(color) {
      const channels = [1, 3, 5].map((offset) => parseInt(color.slice(offset, offset + 2), 16) / 255);
      const [red, green, blue] = channels.map((channel) => (
        channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
      ));
      return 0.2126 * red + 0.7152 * green + 0.0722 * blue;
    }

    function contrastingInk(color) {
      const midpoint = luminance(color) + 0.05;
      return 1.05 / midpoint >= midpoint / 0.05 ? "#FFFFFF" : "#000000";
    }

    function hasLowContrast() {
      const foreground = foregroundColors();
      const background = elements.backgroundColorField.disabled
        ? "#FFFFFF"
        : readColor(elements.backgroundColorField, elements.backgroundHexField);
      if (!foreground.length || !background) {
        return false;
      }

      const backgroundLight = luminance(background);
      const levels = foreground.map(luminance);
      return levels.some((level) => (
        (Math.max(level, backgroundLight) + 0.05) / (Math.min(level, backgroundLight) + 0.05) < 3
      )) || (Math.min(...levels) < backgroundLight && Math.max(...levels) > backgroundLight);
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

      const foregroundColor = normalizeHexColor(
        elements.foregroundHexField.value || elements.foregroundColorField.value,
      );
      const backgroundColor = normalizeHexColor(
        elements.backgroundHexField.value || elements.backgroundColorField.value,
      );

      return Boolean(foregroundColor) && Boolean(backgroundColor) && foregroundColor === backgroundColor;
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
      syncHexFromPicker,
      syncPickerFromHex,
      usesGradientColor,
    };
  }

  app.createColorUtils = createColorUtils;
}());
