const elements = {
  form: document.querySelector("#qr-form"),
  submitButton: document.querySelector("#submit-button"),
  statusBox: document.querySelector("#status"),
  languageButton: document.querySelector("#language-button"),
  languageButtonFlag: document.querySelector("#language-button-flag"),
  languageButtonCode: document.querySelector("#language-button-code"),
  languageMenu: document.querySelector("#language-menu"),
  languageMenuButtons: document.querySelectorAll("[data-language]"),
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
  secondaryColorGroup: document.querySelector("#secondary-color-field"),
  backgroundColorGroup: document.querySelector("#background-color-field"),
  transparentBackgroundField: document.querySelector("#transparent-background"),
  moduleStyleField: document.querySelector("#module-style"),
  eyeStyleField: document.querySelector("#eye-style"),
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
const editorLayout = QRApp.createEditorLayout({ elements, translate: i18n.translate });
const formOptions = QRApp.createFormOptions({
  elements,
  colorUtils,
  setStatus: i18n.setStatus,
  translate: i18n.translate,
  focusField: editorLayout.focusField,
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
    clearErrorStatus();
    invalidatePreview();
    delights.evaluate();
  },
});

i18n.addApplyListener(() => {
  formOptions.updateLogoSizeOutput();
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
  elements.submitButton.disabled = false;
  previewController.clearCurrentPreview();
  i18n.setStatus("status.outdated", "info");
}

async function handleSubmit(event) {
  event.preventDefault();

  if (pendingRequest || !formOptions.validateBeforeSubmit()) {
    return;
  }

  const controller = new AbortController();
  pendingRequest = controller;
  elements.submitButton.disabled = true;
  i18n.setStatus("status.loading", "loading");

  try {
    const blob = await qrApi.generateQrCode(controller.signal, formOptions.getLogoFile());
    if (pendingRequest === controller) {
      previewController.setCurrentPreview(blob);
      i18n.setStatus("status.previewReady", "success");
      editorLayout.revealPreview();
    }
  } catch (error) {
    if (pendingRequest === controller) {
      i18n.setStatus(error.message || "errors.unexpected", "error");
    }
  } finally {
    if (pendingRequest === controller) {
      pendingRequest = null;
      elements.submitButton.disabled = false;
    }
  }
}

function clearErrorStatus() {
  if (elements.statusBox.dataset.state === "error") {
    i18n.setStatus("status.ready", "info");
  }
}

function handleFormActivity(event) {
  if (event.target.closest("#saved-style-dialog") || event.target === elements.filenameField) {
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

elements.form.addEventListener("submit", handleSubmit);
elements.form.addEventListener("input", handleFormActivity);
elements.form.addEventListener("change", handleFormActivity);
editorLayout.exportOptions.addEventListener("input", handleFormActivity);
editorLayout.exportOptions.addEventListener("change", handleFormActivity);
elements.qrTypeField.addEventListener("change", () => {
  formOptions.updateQrTypeFields();
  delights.evaluate();
});
elements.wifiSecurityField.addEventListener("change", formOptions.updateQrTypeFields);
elements.foregroundColorField.addEventListener("input", () => {
  colorUtils.syncHexFromPicker(elements.foregroundColorField, elements.foregroundHexField);
});
elements.foregroundColor2Field.addEventListener("input", () => {
  colorUtils.syncHexFromPicker(elements.foregroundColor2Field, elements.foregroundHex2Field);
});
elements.backgroundColorField.addEventListener("input", () => {
  colorUtils.syncHexFromPicker(elements.backgroundColorField, elements.backgroundHexField);
});
elements.filenameField.addEventListener("input", delights.evaluate);
elements.foregroundHexField.addEventListener("blur", () => {
  colorUtils.syncPickerFromHex(elements.foregroundColorField, elements.foregroundHexField);
  delights.evaluate();
});
elements.foregroundHex2Field.addEventListener("blur", () => {
  colorUtils.syncPickerFromHex(elements.foregroundColor2Field, elements.foregroundHex2Field);
  delights.evaluate();
});
elements.backgroundHexField.addEventListener("blur", () => {
  colorUtils.syncPickerFromHex(elements.backgroundColorField, elements.backgroundHexField);
  delights.evaluate();
});
elements.foregroundColorField.addEventListener("change", delights.evaluate);
elements.foregroundColor2Field.addEventListener("change", delights.evaluate);
elements.backgroundColorField.addEventListener("change", delights.evaluate);
elements.foregroundHexField.addEventListener("change", delights.evaluate);
elements.foregroundHex2Field.addEventListener("change", delights.evaluate);
elements.backgroundHexField.addEventListener("change", delights.evaluate);
elements.foregroundColorField.addEventListener("blur", delights.evaluate);
elements.foregroundColor2Field.addEventListener("blur", delights.evaluate);
elements.backgroundColorField.addEventListener("blur", delights.evaluate);
elements.logoSizeField.addEventListener("input", formOptions.updateLogoSizeOutput);
elements.colorModeField.addEventListener("change", formOptions.updateConditionalOptions);
elements.transparentBackgroundField.addEventListener("change", formOptions.updateConditionalOptions);
elements.logoField.addEventListener("change", () => {
  formOptions.updateLogoFromInput();
  savedStyles.updateLogoAvailability();
});
elements.removeLogoButton.addEventListener("click", () => {
  formOptions.setLogoFile(null);
  invalidatePreview();
  formOptions.updateReadabilityWarnings();
  savedStyles.updateLogoAvailability();
  savedStyles.updateSaveAvailability();
  elements.logoField.focus();
});
elements.downloadButton.addEventListener("click", previewController.downloadCurrentPreview);
elements.copyButton.addEventListener("click", previewController.copyCurrentPreview);
elements.resetOptionsButton.addEventListener("click", () => {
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
savedStyles.init();
delights.evaluate();
