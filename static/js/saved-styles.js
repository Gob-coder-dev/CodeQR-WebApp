// Named presets stored locally with their optional logo files.
(function () {
  const app = window.QRApp || (window.QRApp = {});
  const schemaVersion = 1;

  function openDatabase() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open("qr-saved-styles", 1);
      let blocked = false;
      request.onupgradeneeded = () => {
        const styles = request.result.createObjectStore("styles", { keyPath: "id", autoIncrement: true });
        styles.createIndex("nameKey", "nameKey", { unique: true });
      };
      request.onblocked = () => {
        blocked = true;
        reject(new Error("The saved styles database is blocked."));
      };
      request.onerror = () => reject(request.error);
      request.onsuccess = () => {
        if (blocked) {
          request.result.close();
        } else {
          resolve(request.result);
        }
      };
    });
  }

  async function useStore(mode, operation) {
    const database = await openDatabase();
    try {
      return await new Promise((resolve, reject) => {
        const transaction = database.transaction("styles", mode);
        const request = operation(transaction.objectStore("styles"));
        transaction.oncomplete = () => resolve(request.result);
        transaction.onabort = () => reject(transaction.error);
      });
    } finally {
      database.close();
    }
  }

  function createSavedStyles({ root, formOptions, i18n, onApply }) {
    const library = root.querySelector("#saved-style-library");
    const picker = root.querySelector("#saved-style-picker");
    const pickerToggle = picker.querySelector("summary");
    const list = root.querySelector("#saved-style-list");
    const manage = root.querySelector("#saved-style-manage");
    const create = root.querySelector("#saved-style-new");
    const creation = root.querySelector("#saved-style-creation");
    const dialog = root.querySelector("#saved-style-dialog");
    const title = root.querySelector("#saved-style-dialog-title");
    const manager = root.querySelector("#saved-style-manager");
    const manageList = root.querySelector("#saved-style-manage-list");
    const close = root.querySelector("#saved-style-close");
    const editor = root.querySelector("#saved-style-editor");
    const reuseHint = root.querySelector("#saved-style-reuse");
    const nameField = root.querySelector("#saved-style-name");
    const logoOption = root.querySelector("#saved-style-logo-option");
    const includeLogo = root.querySelector("#saved-style-logo");
    const saveButton = root.querySelector("#saved-style-save");
    const cancel = root.querySelector("#saved-style-cancel");
    const status = root.querySelector("#saved-style-status");
    const pickerStatus = root.querySelector("#saved-style-picker-status");
    const dialogStatus = root.querySelector("#saved-style-dialog-status");
    let ready = false;
    let busy = false;
    let editing = null;
    let message = null;

    function updateText() {
      const titleKey = !manager.hidden ? "styles.manageTitle" : editing ? "styles.renameTitle" : "styles.new";
      title.textContent = i18n.translate(titleKey, { name: editing?.name });
      for (const target of [status, pickerStatus, dialogStatus]) {
        const current = message?.target === target ? message : null;
        target.textContent = current ? i18n.translate(current.key, current.params) : "";
        target.dataset.state = current?.type || "info";
      }
    }

    function notify(key, type = "info", params = {}, inlineStatus = status) {
      message = key ? { key, type, params, target: dialog.open ? dialogStatus : inlineStatus } : null;
      nameField.setAttribute("aria-invalid", String(key === "styles.duplicate" || key === "styles.nameRequired"));
      updateText();
    }

    function updateSaveAvailability() {
      create.disabled = busy || !ready || !formOptions.hasCustomAdvancedOptions();
    }

    function updateControls() {
      const controls = [...picker.querySelectorAll("button"), ...dialog.querySelectorAll("button, input")];
      for (const control of controls) {
        control.disabled = busy || !ready || (control === manage && list.childElementCount === 0);
      }
      updateSaveAvailability();
    }

    function updateLogoAvailability() {
      logoOption.hidden = editing !== null || !formOptions.getLogoFile();
      if (logoOption.hidden) {
        includeLogo.checked = false;
      }
    }

    function action(text, handler) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = text;
      button.addEventListener("click", handler);
      return button;
    }

    function styleChoice(record) {
      const item = document.createElement("li");
      item.append(action(record.name, () => apply(record.id)));
      return item;
    }

    function managementRow(record) {
      const item = document.createElement("li");
      const name = document.createElement("span");
      name.id = `saved-style-label-${record.id}`;
      name.textContent = record.name;
      const actions = document.createElement("div");
      actions.className = "saved-style-actions";
      for (const [key, handler] of [["rename", () => openEditor(record)], ["delete", () => remove(record)]]) {
        const button = action(i18n.translate(`styles.${key}`), handler);
        button.id = `saved-style-${key}-${record.id}`;
        button.className = "secondary-button";
        button.dataset.i18n = `styles.${key}`;
        button.setAttribute("aria-labelledby", `${button.id} ${name.id}`);
        actions.append(button);
      }
      item.append(name, actions);
      return item;
    }

    async function refresh() {
      const stored = await useStore("readonly", (store) => store.getAll());
      const records = stored.filter((record) => record.version === schemaVersion && record.options && typeof record.name === "string");
      list.replaceChildren(...records.map(styleChoice));
      manageList.replaceChildren(...records.map(managementRow));
    }

    async function run(operation, inlineStatus = status) {
      if (busy) {
        return;
      }
      busy = true;
      updateControls();
      try {
        await operation();
      } catch (error) {
        notify(error?.name === "ConstraintError" ? "styles.duplicate" : "styles.storageError", "error", {}, inlineStatus);
      } finally {
        busy = false;
        updateControls();
      }
    }

    function openEditor(record = null) {
      editing = record;
      manager.hidden = true;
      editor.hidden = false;
      reuseHint.hidden = record !== null;
      nameField.value = record?.name ?? "";
      includeLogo.checked = false;
      notify(null);
      updateLogoAvailability();
      if (!dialog.open) {
        dialog.showModal();
      }
      nameField.focus();
    }

    function openManager() {
      picker.open = false;
      editing = null;
      manager.hidden = false;
      editor.hidden = true;
      notify(null);
      if (!dialog.open) {
        pickerToggle.focus({ preventScroll: true });
        dialog.showModal();
      }
      title.focus();
    }

    async function save() {
      const name = nameField.value.trim().normalize("NFC");
      if (!name) {
        notify("styles.nameRequired", "error");
        nameField.focus();
        return;
      }
      const nameKey = name.toLowerCase();
      const record = editing;
      const options = record ? null : formOptions.captureAdvancedOptions();
      if (!record && !options) {
        notify("styles.invalidColors", "error");
        return;
      }
      const logo = !record && includeLogo.checked ? formOptions.getLogoFile() : null;
      if (logo && !formOptions.validateLogo()) {
        notify("validation.logoSize", "error");
        return;
      }

      await run(async () => {
        if (record) {
          const current = await useStore("readwrite", (store) => {
            const request = store.get(record.id);
            request.onsuccess = () => {
              if (request.result) {
                store.put({ ...request.result, name, nameKey });
              }
            };
            return request;
          });
          if (!current) {
            await refresh();
            dialog.close();
            notify("styles.missing", "error", {}, pickerStatus);
            return;
          }
        } else {
          await useStore("readwrite", (store) => store.add({ version: schemaVersion, name, nameKey, options, logo }));
        }
        await refresh();
        dialog.close();
        notify(record ? "styles.renamed" : "styles.saved", "info", { name }, record ? pickerStatus : status);
      });
      if (dialog.open) {
        nameField.focus();
      } else {
        const trigger = record ? pickerToggle : create;
        trigger.focus({ preventScroll: true });
      }
    }

    async function apply(id) {
      picker.open = false;
      pickerToggle.focus({ preventScroll: true });
      await run(async () => {
        const record = await useStore("readonly", (store) => store.get(id));
        if (record?.version !== schemaVersion || !record.options) {
          await refresh();
          notify("styles.missing", "error", {}, pickerStatus);
          return;
        }
        formOptions.applyAdvancedOptions(record.options, record.logo);
        onApply();
        notify("styles.applied", "info", { name: record.name }, pickerStatus);
      }, pickerStatus);
    }

    async function remove(record) {
      if (!window.confirm(i18n.translate("styles.confirmDelete", { name: record.name }))) {
        return;
      }
      await run(async () => {
        await useStore("readwrite", (store) => store.delete(record.id));
        await refresh();
        dialog.close();
        notify("styles.deleted", "info", { name: record.name }, pickerStatus);
      });
    }

    function init() {
      library.hidden = false;
      creation.hidden = false;
      document.addEventListener("click", (event) => {
        if (picker.open && !picker.contains(event.target)) {
          picker.open = false;
        }
      });
      picker.addEventListener("focusout", (event) => {
        if (event.relatedTarget && !picker.contains(event.relatedTarget)) {
          picker.open = false;
        }
      });
      picker.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && picker.open) {
          event.preventDefault();
          picker.open = false;
          pickerToggle.focus();
        }
      });
      create.addEventListener("click", () => openEditor());
      manage.addEventListener("click", openManager);
      close.addEventListener("click", () => dialog.close());
      cancel.addEventListener("click", () => editing ? openManager() : dialog.close());
      dialog.addEventListener("cancel", (event) => {
        if (busy) {
          event.preventDefault();
        }
      });
      saveButton.addEventListener("click", save);
      nameField.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.isComposing) {
          event.preventDefault();
          save();
        }
      });
      return run(async () => {
        await refresh();
        ready = true;
      });
    }

    return { init, updateLogoAvailability, updateSaveAvailability, updateText };
  }

  app.createSavedStyles = createSavedStyles;
}());
