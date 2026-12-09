const elements = {
  form: document.querySelector("#qr-form"),
  submitButton: document.querySelector("#submit-button"),
  statusBox: document.querySelector("#status"),
  qrTypeField: document.querySelector("#qr-type"),
  qrTypeFieldGroups: document.querySelectorAll("[data-qr-type-fields]"),
  textField: document.querySelector("#text"),
  wifiSsidField: document.querySelector("#wifi-ssid"),
  wifiSecurityField: document.querySelector("#wifi-security"),
  wifiPasswordField: document.querySelector("#wifi-password"),
  contactFirstNameField: document.querySelector("#contact-first-name"),
  contactOrgField: document.querySelector("#contact-org"),
  wifiPasswordGroup: document.querySelector("#wifi-password-field"),
  filenameField: document.querySelector("#filename"),
  outputFormatField: document.querySelector("#output-format"),
  errorCorrectionField: document.querySelector("#error-correction"),
  borderSizeField: document.querySelector("#border-size"),
  colorModeField: document.querySelector("#color-mode"),
  foregroundColorField: document.querySelector("#foreground-color"),
  foregroundHexField: document.querySelector("#foreground-color-hex"),
  foregroundColor2Field: document.querySelector("#foreground-color-2"),
  foregroundHex2Field: document.querySelector("#foreground-color-2-hex"),
  backgroundColorField: document.querySelector("#background-color"),
  backgroundHexField: document.querySelector("#background-color-hex"),
  frameColorField: document.querySelector("#frame-color"),
  frameHexField: document.querySelector("#frame-color-hex"),
  secondaryColorGroup: document.querySelector("#secondary-color-field"),
  backgroundColorGroup: document.querySelector("#background-color-field"),
  transparentBackgroundField: document.querySelector("#transparent-background"),
  qualityField: document.querySelector("#quality"),
  logoField: document.querySelector("#logo"),
  savedLogoName: document.querySelector("#saved-logo-name"),
  removeLogoButton: document.querySelector("#remove-logo"),
  logoSizeGroup: document.querySelector("#logo-size-field"),
  logoSizeField: document.querySelector("#logo-size"),
  logoSizeOutput: document.querySelector("#logo-size-output"),
  resetOptionsButton: document.querySelector("#reset-options"),
  preview: document.querySelector("#preview"),
  previewImage: document.querySelector("#preview-image"),
  previewFrame: document.querySelector(".preview-frame"),
  previewOutdated: document.querySelector("#preview-outdated"),
  downloadButton: document.querySelector("#download-button"),
  copyButton: document.querySelector("#copy-button"),
  delightTargets: {
    content: document.querySelector("#content-delight"),
    filename: document.querySelector("#filename-delight"),
    color: document.querySelector("#color-delight"),
    contact: document.querySelector("#contact-delight"),
    wifi: document.querySelector("#wifi-delight"),
  },
  resetDelight: document.querySelector("#reset-delight"),
};

const i18n = QRApp.createI18n({
  languageConfig: window.qrLanguageConfig,
  elements,
});
const colorUtils = QRApp.createColorUtils({ elements });
const colorSummary = document.querySelector("#summary-colors");
const shapeSummary = document.querySelector("#summary-shape");
const logoSummary = document.querySelector("#summary-logo");
const noLogoSummary = document.querySelector("#summary-no-logo");
const selectedLogoImage = document.querySelector("#selected-logo-preview");
const frameSummaryModel = document.querySelector("#summary-frame-model");
const frameSummaryColor = document.querySelector("#summary-frame-color");
const frameSummaryText = document.querySelector("#summary-frame-text");
const frameText = document.querySelector("#frame-text");
const previewController = QRApp.createPreview({
  elements,
  setStatus: i18n.setStatus,
});
const qrApi = QRApp.createQrApi({ elements });
const editorLayout = QRApp.createEditorLayout({ elements });
const locationMap = QRApp.createLocationMap({ translate: i18n.translate });
const logoPicker = QRApp.createLogoPicker({ i18n, colorUtils, onSelect: applyLogo });
const formOptions = QRApp.createFormOptions({
  elements,
  colorUtils,
  setStatus: i18n.setStatus,
  translate: i18n.translate,
  focusField: editorLayout.focusField,
  onLogoChange: logoPicker.updateSelection,
});
const delights = QRApp.createDelights({
  elements,
  colorUtils,
  formOptions,
  i18n,
});
const savedStyles = QRApp.createSavedStyles({
  root: elements.form.querySelector(".advanced-content"),
  formOptions,
  i18n,
  onApply() {
    logoPicker.cancelSelection();
    clearErrorStatus();
    invalidatePreview();
    updateOptionSummaries();
    paletteSuggestions.refresh();
    delights.evaluate();
  },
});

const paletteSuggestions = QRApp.createPaletteSuggestions({
  colorUtils,
  translate: i18n.translate,
  onSurfaceChange: formOptions.updateReadabilityWarnings,
  onApply() {
    elements.foregroundHexField.dispatchEvent(new Event("input", { bubbles: true }));
    updateOptionSummaries();
    delights.evaluate();
  },
});

i18n.addApplyListener(() => {
  locationMap.updateText();
  formOptions.refreshFieldError();
  formOptions.updatePhoneText();
  formOptions.updateLogoSizeOutput();
  logoPicker.updateSelection(formOptions.getLogoFile(), elements.logoField.files.length > 0);
  formOptions.updateReadabilityWarnings();
  savedStyles.updateText();
  updateOptionSummaries();
  paletteSuggestions.refresh(true);
  delights.evaluate();
});

let pendingRequest = null;
let pointerSubmission = false;

function updateOptionSummaries() {
  const { foregroundColor, foregroundColor2, backgroundColor } = colorUtils.fields;
  const colors = [foregroundColor, foregroundColor2, backgroundColor]
    .map(([picker, hex]) => colorUtils.normalizeHexColor(hex.value) ?? picker.value);
  const [foreground, secondary, background] = colorSummary.children;
  foreground.style.backgroundColor = colors[0];
  secondary.style.backgroundColor = colors[1];
  secondary.hidden = !colorUtils.usesGradientColor();
  const transparent = elements.backgroundColorField.disabled;
  background.style.backgroundColor = transparent ? "" : colors[2];
  background.toggleAttribute("data-transparent", transparent);
  colorSummary.setAttribute("aria-label", [
    colors[0],
    ...(secondary.hidden ? [] : [colors[1]]),
    transparent ? i18n.translate("colors.transparent") : colors[2],
  ].join(", "));

  const choice = document.querySelector("#module-style input:checked").closest("label");
  if (shapeSummary.dataset.choice !== choice.title) {
    shapeSummary.replaceChildren(choice.querySelector("svg").cloneNode(true));
    shapeSummary.dataset.choice = choice.title;
    shapeSummary.setAttribute("aria-label", choice.title);
  }

  const source = selectedLogoImage.getAttribute("src");
  logoSummary.hidden = !source;
  noLogoSummary.hidden = Boolean(source);
  noLogoSummary.textContent = i18n.translate("logo.none");
  if (source) {
    logoSummary.src = source;
    logoSummary.alt = i18n.translate("logo.legend");
  } else {
    logoSummary.removeAttribute("src");
  }

  const frame = document.querySelector("#frame-style input:checked");
  const frameChoice = frame.closest("label");
  const frameName = frameChoice.querySelector(".shape-label").textContent;
  if (frameSummaryModel.dataset.style !== frame.value) {
    const sample = frameChoice.querySelector("svg");
    frameSummaryModel.replaceChildren(sample ? sample.cloneNode(true) : frameName);
    frameSummaryModel.dataset.style = frame.value;
  }
  if (frame.value === "none") {
    frameSummaryModel.textContent = frameName;
  }
  frameSummaryModel.setAttribute("aria-label", frameName);
  frameSummaryColor.hidden = !frame.hasAttribute("data-frame-color");
  const frameColor = colorUtils.normalizeHexColor(elements.frameHexField.value) ?? elements.frameColorField.value;
  frameSummaryColor.style.backgroundColor = frameColor;
  frameSummaryColor.setAttribute("aria-label", frameColor);
  frameSummaryText.textContent = frame.hasAttribute("data-frame-caption") ? frameText.value.trim() : "";
}

function invalidatePreview() {
  if (!pendingRequest && elements.preview.hidden) {
    return;
  }

  pendingRequest?.abort();
  pendingRequest = null;
  elements.submitButton.removeAttribute("aria-disabled");
  previewController.markOutdated();
  i18n.setStatus("status.outdated", "info");
}

async function handleSubmit(event) {
  event.preventDefault();
  const animatePreview = pointerSubmission;
  pointerSubmission = false;

  if (pendingRequest || !formOptions.validateBeforeSubmit()) {
    return;
  }

  const controller = new AbortController();
  const submitFocus = document.activeElement;
  const transparent = elements.transparentBackgroundField.checked;
  pendingRequest = controller;
  elements.submitButton.setAttribute("aria-disabled", "true");
  i18n.setStatus("status.loading", "loading");

  try {
    const blob = await qrApi.generateQrCode(controller.signal, formOptions.getLogoFile());
    if (pendingRequest === controller &&
        await previewController.setCurrentPreview(blob, controller.signal, transparent, animatePreview)) {
      i18n.setStatus("status.previewReady", "success");
      editorLayout.revealPreview(submitFocus);
    }
  } catch (error) {
    if (pendingRequest === controller) {
      if (formOptions.showGenerationError(error.message)) {
        i18n.setStatus(elements.preview.hidden ? "" : "status.outdated");
      } else {
        i18n.setStatus(error.message || "errors.unexpected", "error");
      }
    }
  } finally {
    if (pendingRequest === controller) {
      pendingRequest = null;
      elements.submitButton.removeAttribute("aria-disabled");
    }
  }
}

function clearErrorStatus() {
  if (elements.statusBox.dataset.state === "error") {
    i18n.setStatus(elements.preview.hidden ? "" : "status.ready", "info");
  }
}

function applyLogo(file) {
  formOptions.setLogoFile(file);
  updateOptionSummaries();
  clearErrorStatus();
  invalidatePreview();
  formOptions.updateReadabilityWarnings();
  savedStyles.updateLogoAvailability();
  savedStyles.updateSaveAvailability();
  delights.evaluate();
}

function handleFormActivity(event) {
  if (event.target.closest("#saved-style-dialog, #logo-color-options, #location-map-picker, [data-palette-suggestions]") ||
      event.target === elements.filenameField || event.target.id === "show-shape-names") {
    return;
  }
  clearErrorStatus();
  invalidatePreview();
  formOptions.updateReadabilityWarnings();
  paletteSuggestions.refresh();
  savedStyles.updateSaveAvailability();
  if (colorUtils.isColorControl(event.target)) {
    return;
  }

  delights.evaluate();
}

elements.form.noValidate = true;
elements.submitButton.addEventListener("click", (event) => {
  pointerSubmission = event.detail > 0;
});
elements.form.addEventListener("submit", handleSubmit);
elements.form.addEventListener("input", handleFormActivity);
elements.form.addEventListener("change", handleFormActivity);
const advancedOptions = elements.form.querySelector(".advanced-options");
advancedOptions.addEventListener("change", (event) => {
  if (!event.target.matches('input[type="text"]')) {
    updateOptionSummaries();
  }
});
advancedOptions.addEventListener("focusout", (event) => {
  if (event.target.matches('input[type="text"]')) {
    updateOptionSummaries();
  }
});
advancedOptions.addEventListener("toggle", (event) => {
  if (!event.target.open) {
    updateOptionSummaries();
  }
}, true);
editorLayout.exportOptions.addEventListener("input", handleFormActivity);
editorLayout.exportOptions.addEventListener("change", handleFormActivity);
elements.qrTypeField.addEventListener("change", () => {
  formOptions.updateQrTypeFields();
  locationMap.updateVisibility();
  delights.evaluate();
});
elements.wifiSecurityField.addEventListener("change", formOptions.updateQrTypeFields);
for (const [picker, hex] of Object.values(colorUtils.fields)) {
  picker.addEventListener("input", () => {
    colorUtils.syncHexFromPicker(picker, hex);
    delights.evaluate();
  });
  picker.addEventListener("change", delights.evaluate);
  picker.addEventListener("blur", delights.evaluate);
  hex.addEventListener("change", delights.evaluate);
  hex.addEventListener("input", delights.evaluate);
  hex.addEventListener("blur", () => {
    colorUtils.syncPickerFromHex(picker, hex);
    delights.evaluate();
  });
}
elements.filenameField.addEventListener("input", delights.evaluate);
elements.logoSizeField.addEventListener("input", formOptions.updateLogoSizeOutput);
elements.colorModeField.addEventListener("change", formOptions.updateConditionalOptions);
elements.transparentBackgroundField.addEventListener("change", formOptions.updateConditionalOptions);
elements.logoField.addEventListener("change", () => {
  logoPicker.cancelSelection();
  formOptions.updateLogoFromInput();
  savedStyles.updateLogoAvailability();
});
elements.removeLogoButton.addEventListener("click", () => {
  logoPicker.cancelSelection();
  applyLogo(null);
  elements.logoField.focus();
});
elements.downloadButton.addEventListener("click", previewController.downloadCurrentPreview);
elements.copyButton.addEventListener("click", previewController.copyCurrentPreview);
elements.resetOptionsButton.addEventListener("click", () => {
  logoPicker.cancelSelection();
  invalidatePreview();
  formOptions.resetAdvancedOptions();
  updateOptionSummaries();
  paletteSuggestions.refresh();
  savedStyles.updateLogoAvailability();
  savedStyles.updateSaveAvailability();
  delights.registerResetClick();
  delights.evaluate();
});

i18n.bindEvents();
formOptions.updateQrTypeFields();
formOptions.updateLogoSizeOutput();
formOptions.updateConditionalOptions();
i18n.init();
locationMap.updateVisibility();
savedStyles.init();
delights.evaluate();
