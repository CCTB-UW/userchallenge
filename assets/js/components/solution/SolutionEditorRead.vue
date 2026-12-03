<template>
  <div>
    <div v-if="!solution_id" class="text-center text-muted py-3">
      No solution has been created for this challenge
    </div>
    <div v-else>
      <div class="form-group">
        <label>Content</label>
        <textarea
          class="form-control"
          rows="10"
          :value="content"
          disabled="true"
        ></textarea>
      </div>
      <div class="form-group">
        <label>
          State<br />
          <small>Controls who can view this solution</small>
        </label>
        <select class="form-control custom-select" :value="state" disabled>
          <option value="hidden">Hidden</option>
          <option value="visible">Visible</option>
          <option value="solved">Solved</option>
        </select>
      </div>
    </div>
  </div>
</template>

<script>
import CTFd from "../../compat/CTFd";

export default {
  name: "SolutionEditorRead",
  props: {
    challenge_id: Number,
  },
  data: function () {
    return {
      solution_id: null,
      content: "",
      state: "hidden",
    };
  },
  methods: {
    loadSolution: function () {
      CTFd.fetch(`/userchallenge/api/solutions/${this.solution_id}`, {
        method: "GET",
        credentials: "same-origin",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
        },
      })
        .then((response) => response.json())
        .then((response) => {
          if (response.success) {
            this.content = response.data.content || "";
            this.state = response.data.state || "hidden";
          }
        })
        .catch((error) => {
          console.error("Error loading solution:", error);
        });
    },
  },
  created() {
    this.solution_id = window.CHALLENGE_SOLUTION_ID;
    if (this.solution_id) {
      this.loadSolution();
    }
  },
};
</script>
