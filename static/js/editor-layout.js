// Desktop editor layout. Move existing controls so their state survives a resize.
(function () {
  const app = window.QRApp || (window.QRApp = {});

  function createEditorLayout({ elements }) {
    const { form, submitButton, previewImage } = elements;
    const workspace = form.closest(".workspace");
    const previewActions = workspace.querySelector(".preview-actions");
    const previewTitle = workspace.querySelector("#preview-title");
    const exportOptions = form.querySelector(".export-options");
    const resultBody = workspace.querySelector(".result-body");
    const resultControls = workspace.querySelector(".result-controls");
    const desktop = window.matchMedia("(min-width: 901px)");
    resultBody.append(exportOptions);

    function focusField(field) {
      for (let parent = field.parentElement; parent; parent = parent.parentElement) {
        if (parent instanceof HTMLDetailsElement) {
          parent.open = true;
        }
      }
      field.focus({ preventScroll: true });
      field.closest(".field").scrollIntoView({ block: "nearest" });
    }

    function updateLayout() {
      const isDesktop = desktop.matches;
      const focused = document.activeElement;
      resultControls.hidden = !isDesktop;

      if (isDesktop) {
        resultControls.append(submitButton, previewActions);
      } else {
        resultBody.insertBefore(previewActions, exportOptions);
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
      revealPreview(submitFocus) {
        if (desktop.matches) {
          resultBody.scrollTop = 0;
        } else if (document.activeElement === submitFocus) {
          const image = previewImage.getBoundingClientRect();
          const viewportHeight = window.visualViewport?.height ?? window.innerHeight;
          if (image.top < 0 || image.bottom > viewportHeight) {
            previewTitle.focus({ preventScroll: true });
            previewTitle.scrollIntoView();
          }
        }
      },
    };
  }

  app.createEditorLayout = createEditorLayout;
}());
