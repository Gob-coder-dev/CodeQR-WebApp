// Desktop editor layout. Move existing controls so their state survives a resize.
(function () {
  const app = window.QRApp || (window.QRApp = {});

  function createEditorLayout({ elements, translate }) {
    const { form, submitButton } = elements;
    const workspace = form.closest(".workspace");
    const advanced = form.querySelector(".advanced-options");
    const technicalFields = advanced.querySelector(".option-section--format");
    const technicalSummary = technicalFields.querySelector("summary");
    const formatGrid = technicalFields.querySelector(".option-grid");
    const exportFields = [...formatGrid.querySelectorAll(".export-field")];
    const filename = workspace.querySelector(".filename-field");
    const previewActions = workspace.querySelector(".preview-actions");
    const exportOptions = workspace.querySelector(".export-options");
    const resultBody = exportOptions.parentElement;
    const resultControls = workspace.querySelector(".result-controls");
    const desktop = window.matchMedia("(min-width: 901px)");
    function focusField(field) {
      for (let parent = field.parentElement; parent; parent = parent.parentElement) {
        if (parent instanceof HTMLDetailsElement) {
          parent.open = true;
        }
      }
      field.focus();
    }

    function updateLayout() {
      const isDesktop = desktop.matches;
      const focused = document.activeElement;
      exportOptions.hidden = resultControls.hidden = !isDesktop;
      const summaryKey = isDesktop ? "editor.technical" : "advanced.formatLegend";
      technicalSummary.dataset.i18n = summaryKey;
      technicalSummary.textContent = translate(summaryKey);

      if (isDesktop) {
        exportOptions.querySelector(".export-fields").append(...exportFields, filename);
        resultControls.append(submitButton, previewActions);
      } else {
        formatGrid.prepend(...exportFields);
        resultBody.prepend(previewActions);
        resultBody.insertBefore(filename, exportOptions);
        form.append(submitButton);
      }
      if (focused !== document.body && document.activeElement !== focused && focused.getClientRects().length) {
        focused.focus({ preventScroll: true });
      }
    }

    exportOptions.addEventListener("toggle", () => {
      if (exportOptions.open && desktop.matches) {
        resultBody.scrollTop = exportOptions.offsetTop;
      }
    });
    desktop.addEventListener("change", updateLayout);
    if (desktop.matches) {
      updateLayout();
    }

    return {
      exportOptions,
      focusField,
      revealPreview() {
        resultBody.scrollTop = 0;
      },
    };
  }

  app.createEditorLayout = createEditorLayout;
}());
