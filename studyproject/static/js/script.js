(function () {
  var input = document.querySelector('input[type="file"][name="avatar"]');
  var holder = document.querySelector("[data-avatar-preview]");
  var preview = holder && holder.querySelector("img");
  if (!input || !preview) return;
  input.addEventListener("change", function () {
    var file = input.files && input.files[0];
    if (!file) return;
    preview.src = URL.createObjectURL(file);
  });
})();
