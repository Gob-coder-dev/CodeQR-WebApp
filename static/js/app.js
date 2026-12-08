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
  readabilityWarnings: document.querySelector("#readability-warnings"),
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
  delights.evaluate();
});

let pendingRequest = null;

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
    if (pendingRequest === controller && await previewController.setCurrentPreview(blob, controller.signal, transparent)) {
      i18n.setStatus("status.previewReady", "success");
      editorLayout.revealPreview(submitFocus);
    }
  } catch (error) {
    if (pendingRequest === controller) {
      if (formOptions.showGenerationError(error.message)) {
        i18n.setStatus(elements.preview.hidden ? "status.initial" : "status.outdated");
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
    i18n.setStatus("status.ready", "info");
  }
}

function applyLogo(file) {
  formOptions.setLogoFile(file);
  clearErrorStatus();
  invalidatePreview();
  formOptions.updateReadabilityWarnings();
  savedStyles.updateLogoAvailability();
  savedStyles.updateSaveAvailability();
  delights.evaluate();
}

function handleFormActivity(event) {
  if (event.target.closest("#saved-style-dialog, #logo-color-options, #location-map-picker") ||
      event.target === elements.filenameField || event.target.id === "show-shape-names") {
    return;
  }
  clearErrorStatus();
  invalidatePreview();
  formOptions.updateReadabilityWarnings();
  savedStyles.updateSaveAvailability();
  if (colorUtils.isColorControl(event.target)) {
    return;
  }

  delights.evaluate();
}

elements.form.noValidate = true;
elements.form.addEventListener("submit", handleSubmit);
elements.form.addEventListener("input", handleFormActivity);
elements.form.addEventListener("change", handleFormActivity);
editorLayout.exportOptions.addEventListener("input", handleFormActivity);
editorLayout.exportOptions.addEventListener("change", handleFormActivity);
elements.qrTypeField.addEventListener("change", () => {
  formOptions.updateQrTypeFields();
  locationMap.updateVisibility();
  delights.evaluate();
});
elements.wifiSecurityField.addEventListener("change", formOptions.updateQrTypeFields);
for (const [picker, hex] of Object.values(colorUtils.fields)) {
  picker.addEventListener("input", () => colorUtils.syncHexFromPicker(picker, hex));
  picker.addEventListener("change", delights.evaluate);
  picker.addEventListener("blur", delights.evaluate);
  hex.addEventListener("change", delights.evaluate);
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
