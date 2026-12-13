import $ from "jquery";
import CTFd from "./compat/CTFd";
import { ezAlert, ezQuery } from "./compat/ezq";
import "./compat/json";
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

function deleteSelectedChallenges(_event) {
  let challengeIDs = $("input[data-challenge-id]:checked").map(function () {
    return $(this).data("challenge-id");
  });
  let target = challengeIDs.length === 1 ? "challenge" : "challenges";

  const modal = ezQuery({
    title: "Delete Challenges",
    body: `Are you sure you want to delete ${challengeIDs.length} ${target}?`,
    success: function () {
      const reqs = [];
      for (var chalID of challengeIDs) {
        reqs.push(
          CTFd.fetch(`/userchallenge/api/challenges/${chalID}`, {
            method: "DELETE",
          }),
        );
      }
      reloadWhenDone(reqs);
    },
  });
  removeOnClose(modal);
}

function bulkEditChallenges(_event) {
  const checked = $("input[data-challenge-id]:checked");
  let challengeIDs = checked.map(function () {
    return $(this).data("challenge-id");
  });
  let solutionIDs = checked.map(function () {
    return $(this).data("solution-id");
  });

  // Users already linked to any of the selected challenges
  const initial_users = initialUsers(checked);

  var list_users = [];
  var assigned_users = [...initial_users.keys()].sort();

  loadUsersInto(list_users);

  const body = $(`
    <form id="challenges-bulk-edit">
      <div class="form-group">
        <label>Category</label>
        <input type="text" name="category" data-initial="" value="">
      </div>
      <div class="form-group">
        <label>Value</label>
        <input type="number" name="value" data-initial="" value="">
      </div>
      <div class="form-group">
        <label>State</label>
        <select name="state" data-initial="">
          <option value="">--</option>
          <option value="visible">Visible</option>
          <option value="hidden">Hidden</option>
        </select>
      </div>
      <div class="form-group">
        <label>Solution</label>
        <select name="solution" data-initial="">
          <option value="">--</option>
          <option value="visible">Visible</option>
          <option value="hidden">Hidden</option>
          <option value="solved">Solved</option>
        </select>
      </div>
      <div class="form-group">
        <label>Assigned users</label>
        <div id="challenges-bulk-edit-users"></div>
      </div>
    </form>
  `);
  createUserTagInput(
    body.find("#challenges-bulk-edit-users"),
    list_users,
    assigned_users,
  );

  const modal = ezAlert({
    title: "Edit Challenges",
    body: body,
    button: "Submit",
    success: function () {
      // this dialog's form, not an earlier one with the same id
      let data = body.serializeJSON(true);
      // solutions are separate objects, updated through their own endpoint
      const solution_data = { state: data.solution };
      delete data["solution"];
      Object.assign(
        data,
        assignmentChanges(list_users, initial_users, assigned_users),
      );
      const reqs = [];
      if (Object.keys(data).length) {
        for (var chalID of challengeIDs) {
          reqs.push(
            CTFd.fetch(`/userchallenge/api/challenges/${chalID}`, {
              method: "PATCH",
              body: JSON.stringify(data),
            }),
          );
        }
      }
      if (solution_data.state) {
        for (var solID of solutionIDs) {
          if (solID) {
            reqs.push(
              CTFd.fetch(`/api/v1/solutions/${solID}`, {
                method: "PATCH",
                body: JSON.stringify(solution_data),
              }),
            );
          }
        }
      }
      reloadWhenDone(reqs);
    },
  });
  removeOnClose(modal);
}

$(() => {
  $("#challenges-delete-button").click(deleteSelectedChallenges);
  $("#challenges-edit-button").click(bulkEditChallenges);
});
