import $ from "jquery";
import CTFd from "./compat/CTFd";
import { ezAlert } from "./compat/ezq";

export async function fetchAllUsers() {
  const users = [];
  let page = 1;
  while (page) {
    // view=admin: otherwise hidden users (which includes admins) and banned
    // users are left out
    const response = await CTFd.fetch(
      `/api/v1/users?view=admin&per_page=100&page=${page}`,
      { method: "GET" },
    );
    if (!response.ok) {
      throw new Error(`Loading users failed (HTTP ${response.status})`);
    }
    const body = await response.json();
    for (const user of body.data || []) {
      users.push({ id: user.id, name: user.name });
    }
    page = body.meta && body.meta.pagination ? body.meta.pagination.next : null;
  }
  return users;
}

// Tag-style input: type to get name suggestions, add any number of users.
export function createUserTagInput(container, list_users, selected) {
  const box = $(`
    <div class="form-control d-flex flex-wrap align-items-center h-auto"
         style="position: relative; gap: 4px; cursor: text;">
      <input type="search" autocomplete="off" autocorrect="off"
             autocapitalize="off" spellcheck="false" enterkeyhint="done"
             placeholder="Search to add..." aria-label="Add assignee"
             data-1p-ignore data-lpignore="true" data-form-type="other"
             style="border: none; outline: none; flex: 1; min-width: 120px;
                    -webkit-appearance: none; appearance: none;">
      <div class="dropdown-menu w-100" style="top: 100%; left: 0;"></div>
    </div>
  `);
  const input = box.find("input");
  const menu = box.find(".dropdown-menu");
  let matches = [];
  let active = 0;

  function hideMenu() {
    matches = [];
    menu.removeClass("show").empty();
  }

  function renderChips() {
    box.find(".badge").remove();
    selected.forEach((name) => {
      const chip = $(
        '<span class="badge badge-primary p-2"><a href="#" class="text-white ml-2">&times;</a></span>',
      );
      chip.prepend(document.createTextNode(name));
      chip.find("a").on("click", (e) => {
        e.preventDefault();
        selected.splice(selected.indexOf(name), 1);
        renderChips();
        input.focus();
      });
      chip.insertBefore(input);
    });
  }

  function renderMenu() {
    const term = input.val().trim().toLowerCase();
    menu.empty();
    if (!term) {
      hideMenu();
      return;
    }
    matches = list_users
      .map((u) => u.name)
      .filter((n) => n.toLowerCase().includes(term) && !selected.includes(n))
      .slice(0, 10);
    active = Math.min(active, Math.max(matches.length - 1, 0));
    matches.forEach((name, i) => {
      const item = $('<a href="#" class="dropdown-item"></a>').text(name);
      if (i === active) item.addClass("active");
      item.on("mousedown", (e) => {
        e.preventDefault();
        addUser(name);
      });
      menu.append(item);
    });
    menu.toggleClass("show", matches.length > 0);
  }

  function addUser(name) {
    if (!selected.includes(name)) selected.push(name);
    input.val("");
    active = 0;
    renderChips();
    renderMenu();
    input.focus();
  }

  input.on("input", () => {
    active = 0;
    renderMenu();
  });
  input.on("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const step = e.key === "ArrowDown" ? 1 : -1;
      active = (active + step + matches.length) % Math.max(matches.length, 1);
      renderMenu();
    } else if (e.key === "Enter") {
      e.preventDefault(); // don't submit the form
      if (matches.length) addUser(matches[active]);
    } else if (e.key === "Backspace" && !input.val() && selected.length) {
      selected.pop();
      renderChips();
    } else if (e.key === "Escape" && menu.hasClass("show")) {
      // close only the suggestions, not the surrounding modal
      e.preventDefault();
      e.stopPropagation();
      hideMenu();
    }
  });
  input.on("blur", hideMenu);
  input.on("focus", renderMenu);
  box.on("click", () => input.focus());

  container.append(box);
  renderChips();
}

// Read the users already linked to challenges from data-users attributes,
// as rendered server-side: '[{"id": 1, "name": "..."}]'. Returns name -> id.
export function initialUsers(elements) {
  const users = new Map();
  $(elements).each(function () {
    for (const user of $(this).data("users") || []) {
      users.set(user.name, user.id);
    }
  });
  return users;
}

// PATCH fields for /userchallenge/api/challenges/<id>: who was added and who
// was removed compared to the initial assignment.
export function assignmentChanges(list_users, initial_users, assigned_users) {
  const changes = {};
  const added = list_users
    .filter(
      (user) =>
        assigned_users.includes(user.name) && !initial_users.has(user.name),
    )
    .map((user) => user.id);
  const removed = [...initial_users]
    .filter(([name]) => !assigned_users.includes(name))
    .map(([, id]) => id);
  if (added.length) changes.users = added;
  if (removed.length) changes.removed_users = removed;
  return changes;
}

// Load all users into list_users, telling the admin if that fails.
export function loadUsersInto(list_users) {
  fetchAllUsers()
    .then((users) => list_users.push(...users))
    .catch((err) => {
      ezAlert({ title: "Error", body: String(err.message), button: "OK" });
    });
}

// Remove a closed ezAlert/ezQuery modal from the page, so ids stay unique.
export function removeOnClose(modal) {
  modal.on("hidden.bs.modal", () => modal.remove());
  return modal;
}

// Wait for all requests; reload when all succeeded, otherwise list what failed
// (then reload once the admin closed the message).
export function reloadWhenDone(reqs) {
  const settled = reqs.map((req) =>
    req.then(
      async (response) => {
        if (response.ok) return null;
        let detail = "";
        try {
          const body = await response.json();
          detail = body.errors ? JSON.stringify(body.errors) : "";
        } catch (_e) {
          // not JSON
        }
        return `${response.url}: HTTP ${response.status} ${detail}`;
      },
      (err) => `Request failed: ${err.message}`,
    ),
  );
  Promise.all(settled).then((results) => {
    const failures = results.filter(Boolean);
    if (!failures.length) {
      window.location.reload();
      return;
    }
    const body = $(
      "<div><p>Some changes could not be saved:</p><ul></ul></div>",
    );
    for (const failure of failures) {
      body.find("ul").append($("<li></li>").text(failure));
    }
    removeOnClose(
      ezAlert({
        title: "Error",
        body: body,
        button: "OK",
        success: () => window.location.reload(),
      }),
    );
  });
}
