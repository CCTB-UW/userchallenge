import{$ as e}from"../jquery-DDmc7zOD.js";import{C as n,e as m,b as y}from"../CTFd-CjgKpyhN.js";import"../json-Cno3uTaJ.js";import{r as g,a as p,i as k,l as C,c as S,b as O}from"../userTagInput-B9q_ZI9b.js";n.init(window.init);function _(v){let t=e("input[data-challenge-id]:checked").map(function(){return e(this).data("challenge-id")}),s=t.length===1?"challenge":"challenges";const o=m({title:"Delete Challenges",body:`Are you sure you want to delete ${t.length} ${s}?`,success:function(){const l=[];for(var i of t)l.push(n.fetch(`/userchallenge/api/challenges/${i}`,{method:"DELETE"}));g(l)}});p(o)}function $(v){const t=e("input[data-challenge-id]:checked");let s=t.map(function(){return e(this).data("challenge-id")}),o=t.map(function(){return e(this).data("solution-id")});const l=k(t);var i=[],c=[...l.keys()].sort();C(i);const d=e(`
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
  `);S(d.find("#challenges-bulk-edit-users"),i,c);const b=y({title:"Edit Challenges",body:d,button:"Submit",success:function(){let a=d.serializeJSON(!0);const r={state:a.solution};delete a.solution,Object.assign(a,O(i,l,c));const u=[];if(Object.keys(a).length)for(var f of s)u.push(n.fetch(`/userchallenge/api/challenges/${f}`,{method:"PATCH",body:JSON.stringify(a)}));if(r.state)for(var h of o)h&&u.push(n.fetch(`/api/v1/solutions/${h}`,{method:"PATCH",body:JSON.stringify(r)}));g(u)}});p(b)}e(()=>{e("#challenges-delete-button").click(_),e("#challenges-edit-button").click($)});
