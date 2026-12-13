import{$ as e}from"../jquery-DDmc7zOD.js";import{C as r,b as u}from"../CTFd-CjgKpyhN.js";import{i as h,l as d,c as g,b as m,r as b,a as f}from"../userTagInput-B9q_ZI9b.js";r.init(window.init);function v(C){const t=e("#challenge-authors-button"),i=t.data("challenge-id"),a=h(t);var s=[],n=[...a.keys()].sort();d(s);const o=e(`
    <form id="challenge-authors-edit">
      <div class="form-group">
        <label>Assigned users</label>
        <div id="challenge-authors-users"></div>
      </div>
    </form>
  `);g(o.find("#challenge-authors-users"),s,n);const c=u({title:"Manage Challenge Authors",body:o,button:"Submit",success:function(){const l=m(s,a,n);Object.keys(l).length&&b([r.fetch(`/userchallenge/api/challenges/${i}`,{method:"PATCH",body:JSON.stringify(l)})])}});f(c)}e(()=>{e("#challenge-authors-button").click(v)});
