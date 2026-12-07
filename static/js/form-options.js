// Form state, validation, and advanced-option visibility.
(function () {
  const app = window.QRApp || (window.QRApp = {});

  const defaultOptions = {
    foregroundColor: "#000000",
    foregroundColor2: "#0f766e",
    backgroundColor: "#ffffff",
    outputFormat: "png",
    errorCorrection: "medium",
    borderSize: "standard",
    colorMode: "solid",
    moduleStyle: "square",
    eyeStyle: "match",
    eyeCenter: "auto",
    frameStyle: "none",
    frameText: "",
    frameFont: "sans",
    frameColor: "#25241f",
    quality: "medium",
    logoSize: "22",
    transparentBackground: false,
  };
  const maxLogoBytes = 2 * 1024 * 1024;
  const contentRequirements = {
    text: {
      selector: "#text",
      message: "validation.text",
    },
    wifi: {
      selector: "#wifi-ssid",
      message: "validation.wifi",
    },
    email: {
      selector: "#email-to",
      message: "validation.email",
    },
    phone: {
      selector: "#phone-number",
      message: "validation.phone",
    },
    sms: {
      selector: "#sms-number",
      message: "validation.sms",
    },
    contact: {
      selector: "#contact-first-name",
      secondarySelector: "#contact-last-name",
      message: "validation.contact",
    },
    location: {
      selector: "#location-latitude",
      secondarySelector: "#location-longitude",
      message: "validation.location",
    },
  };

  function createFormOptions({ elements, colorUtils, setStatus, translate, focusField, onLogoChange }) {
    const colorFields = colorUtils.fields;
    const moduleAliases = JSON.parse(elements.form.querySelector("#module-style").dataset.moduleAliases);
    const shapePickers = elements.form.querySelectorAll(".shape-picker");
    const frame = {
      picker: elements.form.querySelector("#frame-style"),
      colorOptions: elements.form.querySelector("#frame-color-options"),
      captionOptions: elements.form.querySelector("#frame-caption-options"),
      fontPicker: elements.form.querySelector("#frame-font"),
      currentFont: elements.form.querySelector("#frame-font-current"),
      customChoice: elements.form.querySelector("#frame-custom-choice"),
      fontFilename: elements.form.querySelector("#frame-font-filename"),
      text: elements.form.elements.namedItem("frame_text"),
      font: elements.form.elements.namedItem("frame_font"),
      file: elements.form.elements.namedItem("frame_font_file"),
    };
    const optionFields = {
      outputFormat: elements.outputFormatField,
      errorCorrection: elements.errorCorrectionField,
      borderSize: elements.borderSizeField,
      colorMode: elements.colorModeField,
      moduleStyle: elements.form.elements.namedItem("module_style"),
      eyeStyle: elements.form.elements.namedItem("eye_style"),
      eyeCenter: elements.form.elements.namedItem("eye_center"),
      frameStyle: elements.form.elements.namedItem("frame_style"),
      frameFont: frame.font,
      quality: elements.qualityField,
    };
    let logoFile = null;
    let correctionWithoutLogo = defaultOptions.errorCorrection;
    let fieldError = null;

    function updateShapeSelection(picker) {
      const choice = picker.querySelector("input:checked").closest("label");
      const label = choice.querySelector(".shape-label");
      const selection = picker.querySelector(".shape-current");
      selection.hidden = choice.classList.contains("shape-choice--text");
      selection.dataset.i18n = label.dataset.i18n;
      selection.textContent = label.textContent;
    }

    for (const picker of shapePickers) {
      picker.addEventListener("change", () => updateShapeSelection(picker));
      updateShapeSelection(picker);
    }

    function clearFieldError() {
      if (!fieldError) {
        return;
      }
      const { field, message, description } = fieldError;
      field.removeAttribute("aria-invalid");
      if (description === null) {
        field.removeAttribute("aria-describedby");
      } else {
        field.setAttribute("aria-describedby", description);
      }
      message.remove();
      fieldError = null;
    }

    function showFieldError(field, key) {
      clearFieldError();
      const description = field.getAttribute("aria-describedby");
      const message = document.createElement("p");
      message.id = "qr-field-error";
      message.className = "field-error";
      message.textContent = translate(key);
      field.closest(".field").append(message);
      field.setAttribute("aria-invalid", "true");
      field.setAttribute("aria-describedby", [description, message.id].filter(Boolean).join(" "));
      fieldError = { field, message, description, key };
      focusField(field);
      return false;
    }

    elements.form.addEventListener("input", (event) => {
      if (fieldError?.field === event.target) {
        clearFieldError();
      }
    });
    elements.qrTypeField.addEventListener("change", clearFieldError);

    function normalizeText(value) {
      return (value || "").trim().replace(/\s+/g, " ").toLowerCase();
    }

    function normalizeFilename(value) {
      const normalizedValue = normalizeText(value);
      return normalizedValue.replace(/\.(png|svg)$/i, "");
    }

    function activeContentValue() {
      return elements.qrTypeField.value === "text" ? elements.textField.value.trim() : "";
    }

    function updateLogoSizeOutput() {
      elements.logoSizeOutput.value = `${elements.logoSizeField.value}%`;
      elements.logoSizeOutput.textContent = `${elements.logoSizeField.value}%`;
    }

    function setOptionGroupVisibility(group, isVisible) {
      if (!isVisible && fieldError && group.contains(fieldError.field)) {
        clearFieldError();
      }
      group.hidden = !isVisible;
      group.querySelectorAll("input, select, textarea").forEach((control) => {
        control.disabled = !isVisible;
      });
    }

    function updateQrTypeFields() {
      elements.qrTypeFieldGroups.forEach((group) => {
        setOptionGroupVisibility(group, group.dataset.qrTypeFields === elements.qrTypeField.value);
      });
      setOptionGroupVisibility(
        elements.wifiPasswordGroup,
        elements.qrTypeField.value === "wifi" && elements.wifiSecurityField.value !== "nopass",
      );
    }

    function updateConditionalOptions() {
      setOptionGroupVisibility(elements.secondaryColorGroup, colorUtils.usesGradientColor());
      setOptionGroupVisibility(
        elements.backgroundColorGroup,
        !elements.transparentBackgroundField.checked || optionFields.frameStyle.value !== "none",
      );
      const selectedFrame = frame.picker.querySelector("input:checked");
      const hasCaption = selectedFrame.hasAttribute("data-frame-caption");
      setOptionGroupVisibility(frame.colorOptions, selectedFrame.hasAttribute("data-frame-color"));
      setOptionGroupVisibility(frame.captionOptions, hasCaption);
      const imported = frame.file.files[0];
      setOptionGroupVisibility(frame.customChoice, hasCaption && Boolean(imported));
      frame.fontFilename.textContent = imported?.name ?? "";
      const selectedFont = Array.from(frame.font).find((option) => option.checked);
      frame.currentFont.textContent = selectedFont?.value === "custom"
        ? imported?.name ?? "DM Sans"
        : selectedFont?.getAttribute("aria-label") ?? "DM Sans";
      const hasLogo = Boolean(logoFile);
      setOptionGroupVisibility(elements.logoSizeGroup, hasLogo);
      const correction = elements.errorCorrectionField;
      if (!correction.disabled) {
        correctionWithoutLogo = correction.value;
      }
      correction.value = hasLogo ? "high" : correctionWithoutLogo;
      correction.disabled = hasLogo;
      elements.removeLogoButton.hidden = !hasLogo;
      elements.savedLogoName.hidden = !hasLogo || elements.logoField.files.length > 0;
      elements.savedLogoName.textContent = elements.savedLogoName.hidden ? "" : logoFile.name;
      onLogoChange(logoFile, elements.logoField.files.length > 0);
    }

    frame.picker.addEventListener("change", updateConditionalOptions);
    frame.fontPicker.addEventListener("change", updateConditionalOptions);
    frame.customChoice.addEventListener("change", updateConditionalOptions);
    frame.file.addEventListener("change", () => {
      frame.font.value = frame.file.files.length ? "custom" : defaultOptions.frameFont;
      updateConditionalOptions();
    });

    function getLogoFile() {
      return logoFile;
    }

    function updateLogoFromInput() {
      logoFile = elements.logoField.files[0] ?? null;
      updateConditionalOptions();
    }

    function setLogoFile(file) {
      elements.logoField.value = "";
      logoFile = file instanceof File && file.size <= maxLogoBytes ? file : null;
      updateConditionalOptions();
    }

    function validateQrContent() {
      const qrType = elements.qrTypeField.value;
      const requirement = contentRequirements[qrType] || contentRequirements.text;
      const field = document.querySelector(requirement.selector);
      const secondaryField = requirement.secondarySelector
        ? document.querySelector(requirement.secondarySelector)
        : null;

      const primaryValue = qrType === "wifi" ? field.value : field.value.trim();
      if (!primaryValue || (secondaryField && !secondaryField.value.trim())) {
        return showFieldError(primaryValue ? secondaryField : field, requirement.message);
      }

      for (const control of elements.form.querySelectorAll('input:is([type="email"], [type="url"]):enabled')) {
        if (control.validity.typeMismatch) {
          return showFieldError(control, control.type === "email" ? "validation.invalidEmail" : "validation.invalidUrl");
        }
      }

      return true;
    }

    function updateReadabilityWarnings() {
      const messages = [];
      const hasFrame = optionFields.frameStyle.value !== "none";
      if (colorUtils.hasLowContrast()) {
        messages.push("readability.contrast");
      }
      if (elements.transparentBackgroundField.checked && !hasFrame) {
        messages.push("readability.transparent");
      }
      if (elements.borderSizeField.value === "small" && !hasFrame) {
        messages.push("readability.margin");
      }
      if (!["square", "rounded", "match"].includes(optionFields.eyeStyle.value) ||
          !["auto", "square"].includes(optionFields.eyeCenter.value)) {
        messages.push("readability.eyes");
      }
      if (logoFile && Number(elements.logoSizeField.value) > 22) {
        messages.push("readability.logo");
      }

      const warnings = elements.readabilityWarnings;
      const labels = messages.map((message) => translate(message));
      const previousLabels = Array.from(warnings.children, (item) => item.textContent);
      if (labels.length === previousLabels.length && labels.every((label, index) => label === previousLabels[index])) {
        return;
      }

      warnings.hidden = labels.length === 0;
      warnings.replaceChildren(...labels.map((label) => {
        const item = document.createElement("li");
        item.textContent = label;
        return item;
      }));
    }

    function validateBeforeSubmit() {
      clearFieldError();
      updateQrTypeFields();
      updateConditionalOptions();

      if (!validateQrContent()) {
        return false;
      }

      if (!frame.file.disabled && frame.font.value === "custom" && frame.text.value.trim()) {
        const file = frame.file.files[0];
        if (!file) {
          return showFieldError(frame.file, "validation.frameFontRequired");
        }
        if (file.size > Number(frame.file.dataset.maxBytes)) {
          return showFieldError(frame.file, "validation.frameFontSize");
        }
      }

      return validateLogo() && validateColors();
    }

    function validateLogo() {
      if (logoFile && logoFile.size > maxLogoBytes) {
        return showFieldError(elements.logoField, "validation.logoSize");
      }

      return true;
    }

    function validateColors() {
      for (const [picker, hex, error] of Object.values(colorFields)) {
        if (!picker.disabled && !colorUtils.syncPickerFromHex(picker, hex)) {
          return showFieldError(hex, error);
        }
      }

      return true;
    }

    function readAdvancedOptions() {
      const options = Object.fromEntries(Object.entries(optionFields).map(([key, field]) => [key, field.value]));
      for (const [key, [picker, hex]] of Object.entries(colorFields)) {
        options[key] = colorUtils.normalizeHexColor(hex.value) ?? picker.value.toUpperCase();
      }
      if (elements.errorCorrectionField.disabled) {
        options.errorCorrection = correctionWithoutLogo;
      }
      options.logoSize = elements.logoSizeField.value;
      options.transparentBackground = elements.transparentBackgroundField.checked;
      if (elements.frameColorField.disabled) {
        options.frameColor = defaultOptions.frameColor.toUpperCase();
      }
      options.frameText = frame.text.disabled ? defaultOptions.frameText : frame.text.value.trim();
      options.frameFont = frame.text.disabled || frame.font.value === "custom" ? defaultOptions.frameFont : frame.font.value;
      return options;
    }

    function hasCustomAdvancedOptions() {
      if (logoFile) {
        return true;
      }

      const options = readAdvancedOptions();
      return Object.entries(defaultOptions).some(([key, defaultValue]) => {
        if (
          key === "logoSize" ||
          (key === "foregroundColor2" && !colorUtils.usesGradientColor()) ||
          (key === "backgroundColor" && options.transparentBackground && options.frameStyle === "none")
        ) {
          return false;
        }
        return options[key] !== (key in colorFields ? defaultValue.toUpperCase() : defaultValue);
      });
    }

    function captureAdvancedOptions() {
      return validateColors() ? readAdvancedOptions() : null;
    }

    function applyAdvancedOptions(options, file = null) {
      clearFieldError();
      if (Object.hasOwn(moduleAliases, options.moduleStyle)) {
        options = { ...options, moduleStyle: moduleAliases[options.moduleStyle] };
      }
      if (["hexagon", "octagon", "beveled", "heart", "drop", "cross"].includes(options.eyeStyle)) {
        options = { ...options, eyeStyle: "square", eyeCenter: options.eyeStyle };
      }
      for (const [key, field] of Object.entries(optionFields)) {
        const valid = (key !== "frameFont" || options[key] !== "custom") &&
          Array.from(field.options ?? field).some((option) => option.value === options[key]);
        field.value = valid ? options[key] : defaultOptions[key];
      }
      frame.text.value = typeof options.frameText === "string" ? options.frameText.slice(0, frame.text.maxLength) : "";
      shapePickers.forEach(updateShapeSelection);
      for (const [key, [picker, hex]] of Object.entries(colorFields)) {
        const value = typeof options[key] === "string" ? colorUtils.normalizeHexColor(options[key]) : null;
        picker.value = (value ?? defaultOptions[key]).toLowerCase();
        colorUtils.syncHexFromPicker(picker, hex);
      }
      elements.transparentBackgroundField.checked = options.transparentBackground === true;
      elements.logoSizeField.value = /^(?:[12][0-9]|30)$/.test(options.logoSize) ? options.logoSize : defaultOptions.logoSize;
      correctionWithoutLogo = elements.errorCorrectionField.value;
      setLogoFile(file);
      updateLogoSizeOutput();
      updateReadabilityWarnings();
    }

    function resetAdvancedOptions() {
      applyAdvancedOptions(defaultOptions);
      setStatus("status.optionsReset", "info");
    }

    return {
      activeContentValue,
      applyAdvancedOptions,
      captureAdvancedOptions,
      getLogoFile,
      hasCustomAdvancedOptions,
      normalizeFilename,
      normalizeText,
      resetAdvancedOptions,
      refreshFieldError() {
        if (fieldError) {
          fieldError.message.textContent = translate(fieldError.key);
        }
      },
      setLogoFile,
      updateConditionalOptions,
      updateLogoSizeOutput,
      updateLogoFromInput,
      updateQrTypeFields,
      updateReadabilityWarnings,
      validateBeforeSubmit,
      validateLogo,
    };
  }

  app.createFormOptions = createFormOptions;
}());
