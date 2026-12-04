// Desktop editor layout. Move existing controls so their state survives a resize.
(function () {
  const app = window.QRApp || (window.QRApp = {});

  function createEditorLayout({ elements, translate }) {
    const { form, preview, submitButton } = elements;
    const workspace = form.closest(".workspace");
    const tabList = form.querySelector(".settings-tabs");
    const tabs = Array.from(tabList.querySelectorAll("[role=tab]"));
    const advanced = form.querySelector(".advanced-options");
    const panels = [form.querySelector(".content-section"), advanced].map((section, index) => {
      const panel = document.createElement("div");
      panel.id = tabs[index].getAttribute("aria-controls");
      section.before(panel);
      panel.append(section);
      return panel;
    });
    const technicalOptions = advanced.querySelector(".technical-options");
    const technicalFields = advanced.querySelector(".option-section--format");
    const technicalLegend = technicalFields.querySelector("legend");
    const colors = advanced.querySelector(".option-section--colors");
    const formatGrid = technicalFields.querySelector(".option-grid");
    const exportFields = [...formatGrid.querySelectorAll(".export-field")];
    const filename = preview.querySelector(".filename-field");
    const previewActions = preview.querySelector(".preview-actions");
    const exportOptions = workspace.querySelector(".export-options");
    const resultBody = exportOptions.parentElement;
    const resultControls = workspace.querySelector(".result-controls");
    const desktop = window.matchMedia("(min-width: 901px)");
    let activeTab = 0;
    let mobileOptionsOpen = false;

    function selectTab(index) {
      activeTab = index;
      tabs.forEach((tab, tabIndex) => {
        const selected = tabIndex === index;
        tab.setAttribute("aria-selected", String(selected));
        tab.tabIndex = selected ? 0 : -1;
        panels[tabIndex].hidden = !selected;
      });
    }

    function activateTab(index) {
      selectTab(index);
      if (panels[index].getBoundingClientRect().top < tabList.getBoundingClientRect().bottom) {
        form.scrollIntoView({ block: "start" });
      }
      tabs[index].focus({ preventScroll: true });
    }

    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => activateTab(index));
      tab.addEventListener("keydown", (event) => {
        const nextTab = { ArrowLeft: 1 - index, ArrowRight: 1 - index, Home: 0, End: 1 }[event.key];
        if (nextTab !== undefined) {
          event.preventDefault();
          activateTab(nextTab);
        }
      });
    });

    function focusField(field) {
      if (desktop.matches) {
        const index = panels.findIndex((panel) => panel.contains(field));
        if (index !== -1) {
          selectTab(index);
        }
      }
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
      const focusedPanel = panels.findIndex((panel) => panel.contains(focused));
      workspace.classList.toggle("desktop-editor", isDesktop);
      for (const element of [tabList, technicalOptions, exportOptions, resultControls]) {
        element.hidden = !isDesktop;
      }
      const legendKey = isDesktop ? "editor.technicalLegend" : "advanced.formatLegend";
      technicalLegend.dataset.i18n = legendKey;
      technicalLegend.textContent = translate(legendKey);

      if (isDesktop) {
        mobileOptionsOpen = advanced.open;
        advanced.open = true;
        technicalOptions.append(technicalFields);
        exportOptions.querySelector(".export-fields").append(...exportFields, filename);
        resultControls.append(submitButton, previewActions);
        panels.forEach((panel, index) => {
          panel.setAttribute("role", "tabpanel");
          panel.setAttribute("aria-labelledby", tabs[index].id);
        });
        selectTab(focusedPanel === -1 ? activeTab : focusedPanel);
      } else {
        advanced.open = mobileOptionsOpen || focusedPanel === 1;
        colors.before(technicalFields);
        formatGrid.prepend(...exportFields);
        preview.append(filename, previewActions);
        form.append(submitButton);
        panels.forEach((panel) => {
          panel.hidden = false;
          panel.removeAttribute("role");
          panel.removeAttribute("aria-labelledby");
        });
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
