// Ask before removing an item from cart or wishlist
document.querySelectorAll("button").forEach(function (button) {
  if (button.textContent.trim() === "Remove") {
    button.addEventListener("click", function (event) {
      if (!confirm("Remove this item?")) event.preventDefault();
    });
  }
});
