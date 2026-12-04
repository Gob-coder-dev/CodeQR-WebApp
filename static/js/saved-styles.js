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
    const select = root.querySelector("#saved-style-select");
    const picker = root.querySelector("#saved-style-picker");
    const editor = root.querySelector("#saved-style-editor");
    const nameField = root.querySelector("#saved-style-name");
    const logoOption = root.querySelector("#saved-style-logo-option");
    const includeLogo = root.querySelector("#saved-style-logo");
    const status = root.querySelector("#saved-style-status");
    const actions = Object.fromEntries(["apply", "rename", "delete", "new", "save", "cancel"].map(
      (key) => [key, root.querySelector(`#saved-style-${key}`)],
    ));
    let records = [];
    let ready = false;
    let busy = false;
    let editingId = null;
    let editorTrigger = actions.new;
    let message = null;

    function updateText() {
      if (select.options.length) {
        select.options[0].textContent = i18n.translate("styles.chooseOne");
      }
      status.textContent = message ? i18n.translate(message.key, message.params) : "";
    }

    function notify(key, type = "info", params = {}) {
      message = key ? { key, params } : null;
      status.dataset.state = type;
      nameField.setAttribute("aria-invalid", String(key === "styles.duplicate" || key === "styles.nameRequired"));
      updateText();
    }

    function updateControls() {
      const unavailable = busy || !ready;
      select.disabled = unavailable || !editor.hidden || records.length === 0;
      actions.apply.disabled = actions.rename.disabled = actions.delete.disabled = select.disabled || !select.value;
      actions.new.disabled = unavailable || !editor.hidden;
      nameField.disabled = includeLogo.disabled = actions.save.disabled = actions.cancel.disabled = unavailable;
    }

    function updateLogoAvailability() {
      logoOption.hidden = editingId !== null || !formOptions.getLogoFile();
      if (logoOption.hidden) {
        includeLogo.checked = false;
      }
    }

    async function refresh(id = select.value) {
      const stored = await useStore("readonly", (store) => store.getAll());
      records = stored.filter((record) => record.version === schemaVersion && record.options && typeof record.name === "string");
      picker.hidden = records.length === 0;
      select.replaceChildren(new Option("", ""), ...records.map((record) => new Option(record.name, record.id)));
      select.value = String(id);
      if (select.selectedIndex === -1) {
        select.selectedIndex = 0;
      }
      updateText();
    }

    async function run(operation) {
      if (busy) {
        return;
      }
      busy = true;
      updateControls();
      try {
        await operation();
      } catch (error) {
        notify(error?.name === "ConstraintError" ? "styles.duplicate" : "styles.storageError", "error");
      } finally {
        busy = false;
        updateControls();
      }
    }

    function openEditor(record, trigger) {
      editingId = record?.id ?? null;
      editorTrigger = trigger;
      nameField.value = record?.name ?? "";
      includeLogo.checked = false;
      editor.hidden = false;
      notify(null);
      updateLogoAvailability();
      updateControls();
      nameField.focus();
    }

    async function save() {
      const name = nameField.value.trim().normalize("NFC");
      if (!name) {
        notify("styles.nameRequired", "error");
        nameField.focus();
        return;
      }
      const nameKey = name.toLowerCase();
      const id = editingId;
      const options = id === null ? formOptions.captureAdvancedOptions() : null;
      if (id === null && !options) {
        notify("styles.invalidColors", "error");
        return;
      }
      const logo = id === null && includeLogo.checked ? formOptions.getLogoFile() : null;
      if (logo && !formOptions.validateLogo()) {
        notify("validation.logoSize", "error");
        return;
      }

      await run(async () => {
        let savedId = id;
        if (id === null) {
          savedId = await useStore("readwrite", (store) => store.add({ version: schemaVersion, name, nameKey, options, logo }));
        } else {
          const current = await useStore("readwrite", (store) => {
            const request = store.get(id);
            request.onsuccess = () => {
              if (request.result) {
                store.put({ ...request.result, name, nameKey });
              }
            };
            return request;
          });
          if (!current) {
            await refresh();
            editor.hidden = true;
            notify("styles.missing", "error");
            return;
          }
        }
        await refresh(savedId);
        editor.hidden = true;
        notify(id === null ? "styles.saved" : "styles.renamed", "info", { name });
      });
      (editor.hidden ? actions.new : nameField).focus();
    }

    function init() {
      root.hidden = false;
      select.addEventListener("change", updateControls);
      actions.new.addEventListener("click", () => openEditor(null, actions.new));
      actions.rename.addEventListener("click", () => {
        const record = records.find(({ id }) => id === Number(select.value));
        if (record) {
          openEditor(record, actions.rename);
        }
      });
      actions.cancel.addEventListener("click", () => {
        editor.hidden = true;
        notify(null);
        updateControls();
        editorTrigger.focus();
      });
      actions.save.addEventListener("click", save);
      nameField.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.isComposing) {
          event.preventDefault();
          save();
        }
      });
      actions.apply.addEventListener("click", async () => {
        await run(async () => {
          const record = await useStore("readonly", (store) => store.get(Number(select.value)));
          if (record?.version !== schemaVersion || !record.options) {
            await refresh();
            notify("styles.missing", "error");
            return;
          }
          formOptions.applyAdvancedOptions(record.options, record.logo);
          onApply();
          notify("styles.applied", "info", { name: record.name });
        });
        (actions.apply.disabled ? actions.new : actions.apply).focus();
      });
      actions.delete.addEventListener("click", async () => {
        const record = records.find(({ id }) => id === Number(select.value));
        if (!record || !window.confirm(i18n.translate("styles.confirmDelete", { name: record.name }))) {
          return;
        }
        await run(async () => {
          await useStore("readwrite", (store) => store.delete(record.id));
          await refresh("");
          notify("styles.deleted", "info", { name: record.name });
        });
        (select.disabled ? actions.new : select).focus();
      });
      return run(async () => {
        await refresh();
        ready = true;
      });
    }

    return { init, updateLogoAvailability, updateText };
  }

  app.createSavedStyles = createSavedStyles;
}());
