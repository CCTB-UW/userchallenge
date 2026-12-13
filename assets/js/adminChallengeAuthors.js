import $ from "jquery";
import CTFd from "./compat/CTFd";
import { ezAlert } from "./compat/ezq";
import {
  assignmentChanges,
  createUserTagInput,
  initialUsers,
  loadUsersInto,
  reloadWhenDone,
  removeOnClose,
} from "./userTagInput";

// The admin page already runs the core bootstrap; this bundle has its own
// CTFd instance and only needs its config (urlRoot, csrfNonce).
CTFd.init(window.init);

function manageChallengeAuthors(_event) {
  const button = $("#challenge-authors-button");
  const challengeID = button.data("challenge-id");
  const initial_users = initialUsers(button);

  var list_users = [];
  var assigned_users = [...initial_users.keys()].sort();

  loadUsersInto(list_users);

  const body = $(`
    <form id="challenge-authors-edit">
      <div class="form-group">
        <label>Assigned users</label>
        <div id="challenge-authors-users"></div>
      </div>
    </form>
  `);
  createUserTagInput(
    body.find("#challenge-authors-users"),
    list_users,
    assigned_users,
  );

  const modal = ezAlert({
    title: "Manage Challenge Authors",
    body: body,
    button: "Submit",
    success: function () {
      const data = assignmentChanges(list_users, initial_users, assigned_users);
      if (!Object.keys(data).length) {
        return;
      }
      reloadWhenDone([
        CTFd.fetch(`/userchallenge/api/challenges/${challengeID}`, {
          method: "PATCH",
          body: JSON.stringify(data),
        }),
      ]);
    },
  });
  removeOnClose(modal);
}

$(() => {
  $("#challenge-authors-button").click(manageChallengeAuthors);
});
