document.addEventListener("DOMContentLoaded", function () {
  const addButton = document.getElementById("add-row");
  const items = document.getElementById("bill-items");
  const template = document.getElementById("row-template");
  if (addButton && items && template) {
    addButton.addEventListener("click", function () {
      items.appendChild(template.content.cloneNode(true));
    });
    items.addEventListener("click", function (event) {
      if (event.target.classList.contains("remove-row")) {
        const rows = items.querySelectorAll(".bill-row");
        if (rows.length > 1) event.target.closest(".bill-row").remove();
      }
    });
  }
});
