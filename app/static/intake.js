(() => {
  const form = document.querySelector("[data-intake]");
  if (!form) return;

  const get = (name) => form.querySelector(`[data-${name}]`);
  const byMode = (target, mode) => form.querySelector(`input[name="${target}_mode"][value="${mode}"]`);
  const existingCustomer = byMode("customer", "existing");
  const existingDevice = byMode("device", "existing");
  const newDevice = byMode("device", "new");
  const customerId = get("customer-id");
  const customerName = get("customer-name");
  const search = get("customer-search");
  const results = get("customer-results");
  const searchFeedback = get("search-feedback");
  const deviceFeedback = get("device-feedback");
  const deviceSelect = get("device-select");
  const hasCustomer = () => Boolean(customerId.value && customerName.textContent.trim());
  const validId = (value) => /^[1-9]\d*$/.test(String(value));
  let searchTimer;
  let searchRequest;
  let deviceRequest;
  let deviceLoading = false;

  function setFields(name, visible) {
    const panel = get(name);
    panel.hidden = !visible;
    panel.disabled = !visible;
  }

  function syncMode() {
    const found = existingCustomer.checked && hasCustomer();
    const waiting = existingCustomer.checked && !found;
    const loading = found && deviceLoading;
    setFields("customer-new", !existingCustomer.checked);
    setFields("customer-existing", existingCustomer.checked);
    get("customer-selection").hidden = !found;
    get("customer-lookup").hidden = found;
    get("device-wait").hidden = !waiting;
    get("device-switch").hidden = !found || loading;
    get("device-feedback").hidden = !found;
    existingDevice.disabled = !found || deviceSelect.options.length < 2;
    if (existingDevice.disabled) newDevice.checked = true;
    setFields("device-existing", !waiting && !loading && existingDevice.checked);
    setFields("device-new", !waiting && !loading && newDevice.checked);
  }

  function hideResults() {
    results.hidden = true;
    results.replaceChildren();
  }

  function cancelSearch() {
    clearTimeout(searchTimer);
    if (searchRequest) searchRequest.abort();
    searchRequest = null;
    hideResults();
  }

  function option(value, label) {
    const item = document.createElement("option");
    item.value = value;
    item.textContent = label;
    return item;
  }

  async function loadDevices(id) {
    if (deviceRequest) deviceRequest.abort();
    const request = new AbortController();
    deviceRequest = request;
    deviceLoading = true;
    deviceSelect.replaceChildren(option("", "Select a device"));
    deviceFeedback.textContent = "Loading devices…";
    syncMode();
    try {
      const url = new URL(form.dataset.devicesUrl, document.baseURI);
      url.pathname = url.pathname.replace(/\/0(?=\/devices$)/, `/${id}`);
      const response = await fetch(url, {signal: request.signal, headers: {Accept: "application/json"}});
      if (!response.ok) throw new Error("Devices unavailable");
      const {devices} = await response.json();
      if (deviceRequest !== request) return;
      for (const device of devices) {
        if (!validId(device.device_id)) continue;
        const label = device.device_label || device.device_type || `Device ${device.device_id}`;
        deviceSelect.append(option(device.device_id, device.serial_number ? `${label} (${device.serial_number})` : label));
      }
      if (deviceSelect.options.length > 1) {
        existingDevice.checked = true;
        deviceFeedback.textContent = "";
      } else {
        deviceFeedback.textContent = "This customer has no devices on file. Add one below.";
      }
    } catch (error) {
      if (deviceRequest === request && error.name !== "AbortError") {
        deviceFeedback.textContent = "Could not load devices. Change the customer to try again, or add a new device.";
      }
    } finally {
      if (deviceRequest === request) {
        deviceRequest = null;
        deviceLoading = false;
        syncMode();
      }
    }
  }

  function chooseCustomer(customer) {
    cancelSearch();
    customerId.value = customer.customer_id;
    customerName.textContent = customer.name;
    get("customer-info").textContent = customer.phone || customer.email || customer.city || "";
    searchFeedback.textContent = "";
    loadDevices(customerId.value);
    get("change-customer").focus();
  }

  function renderCustomers(customers) {
    const rows = [];
    for (const customer of customers) {
      if (!validId(customer.customer_id) || typeof customer.name !== "string" || !customer.name.trim()) continue;
      const row = document.createElement("li");
      const button = document.createElement("button");
      const name = document.createElement("strong");
      const info = document.createElement("span");
      button.type = "button";
      button.dataset.customerResult = customer.customer_id;
      name.textContent = customer.name;
      info.textContent = [customer.phone, customer.email, customer.city].filter(Boolean).join(" · ");
      button.append(name, info);
      button.addEventListener("click", () => chooseCustomer(customer));
      row.append(button);
      rows.push(row);
    }
    results.replaceChildren(...rows);
    results.hidden = rows.length === 0;
    searchFeedback.textContent = rows.length ? `${rows.length} ${rows.length === 1 ? "customer" : "customers"} found.` : "No customers match that search.";
  }

  function scheduleSearch() {
    cancelSearch();
    const term = search.value.trim();
    searchFeedback.textContent = "";
    if (term.length < 2 || !existingCustomer.checked || hasCustomer()) return;
    searchTimer = setTimeout(async () => {
      const request = new AbortController();
      searchRequest = request;
      searchFeedback.textContent = "Searching…";
      try {
        const url = new URL(form.dataset.searchUrl, document.baseURI);
        url.searchParams.set("q", term);
        const response = await fetch(url, {signal: request.signal, headers: {Accept: "application/json"}});
        if (!response.ok) throw new Error("Search unavailable");
        const {customers} = await response.json();
        if (searchRequest === request) renderCustomers(customers);
      } catch (error) {
        if (searchRequest === request && error.name !== "AbortError") searchFeedback.textContent = "Search is unavailable. Try again.";
      } finally {
        if (searchRequest === request) searchRequest = null;
      }
    }, 260);
  }

  get("change-customer").addEventListener("click", () => {
    if (deviceRequest) deviceRequest.abort();
    deviceRequest = null;
    deviceLoading = false;
    customerId.value = "";
    customerName.textContent = "";
    deviceSelect.replaceChildren(option("", "Select a device"));
    deviceFeedback.textContent = "";
    syncMode();
    search.focus();
    scheduleSearch();
  });

  for (const mode of form.querySelectorAll('input[name="customer_mode"]')) {
    mode.addEventListener("change", () => {
      syncMode();
      if (existingCustomer.checked && !hasCustomer()) {
        search.focus();
        scheduleSearch();
      } else cancelSearch();
    });
  }
  for (const mode of form.querySelectorAll('input[name="device_mode"]')) mode.addEventListener("change", syncMode);

  search.addEventListener("input", scheduleSearch);
  search.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      cancelSearch();
      searchFeedback.textContent = "";
      return;
    }
    const first = results.querySelector("button");
    if (event.key === "Enter") {
      event.preventDefault();
      if (first) first.click();
      else scheduleSearch();
    } else if (event.key === "ArrowDown" && first) {
      event.preventDefault();
      first.focus();
    }
  });
  results.addEventListener("keydown", (event) => {
    const options = Array.from(results.querySelectorAll("button"));
    const current = options.indexOf(document.activeElement);
    if (event.key === "Escape") {
      event.preventDefault();
      cancelSearch();
      searchFeedback.textContent = "";
      search.focus();
    } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const next = current + (event.key === "ArrowDown" ? 1 : -1);
      if (next < 0) search.focus();
      else options[Math.min(next, options.length - 1)]?.focus();
    }
  });

  form.addEventListener("submit", (event) => {
    if (!existingCustomer.checked) return;
    if (!hasCustomer()) {
      event.preventDefault();
      searchFeedback.textContent = "Select a customer before opening the ticket.";
      search.focus();
    } else if (deviceLoading) event.preventDefault();
  });
  syncMode();
})();
