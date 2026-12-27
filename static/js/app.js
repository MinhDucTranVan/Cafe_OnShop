document.addEventListener("DOMContentLoaded", function () {

    // ==============================
    // 1. ELEMENTS
    // ==============================

    const modalElement = document.getElementById(
        "productOptionsModal"
    );

    const productForm = document.getElementById(
        "productOptionsForm"
    );

    const quantityInput = document.getElementById(
        "productQuantity"
    );

    const cartToastElement = document.getElementById(
        "cartToast"
    );


    // Định dạng tiền Việt Nam
    function formatVND(amount) {

        return new Intl.NumberFormat("vi-VN").format(amount) + "đ";

    }


    // ==============================
    // 2. UPDATE CART BADGE
    // ==============================

    function updateCartBadge(itemCount) {

        const badge = document.getElementById("cartCountBadge");

        if (!badge) return;

        badge.textContent = itemCount;

        badge.classList.toggle("d-none", itemCount === 0);

    }


    // ==============================
    // 3. SHOW NOTIFICATION
    // ==============================

    function showCartToast(message) {

        if (!cartToastElement) return;

        document.getElementById(
            "cartToastMessage"
        ).textContent = message;

        const toast = bootstrap.Toast.getOrCreateInstance(
            cartToastElement,
            { delay: 2500 }
        );

        toast.show();

    }


    // ==============================
    // 4. REFRESH CART COUNT
    // ==============================

    async function refreshCartCount() {

        try {

            const response = await fetch("/api/cart");

            if (!response.ok) return;

            const data = await response.json();

            updateCartBadge(data.item_count);

        } catch (error) {

            console.error("Không thể tải giỏ hàng:", error);

        }

    }

    refreshCartCount();


    // ==============================
    // 5. PRODUCT OPTION MODAL
    // ==============================

    if (modalElement && productForm) {

        const productModal = bootstrap.Modal.getOrCreateInstance(
            modalElement
        );


        // Các phần tử trong Modal
        const modalProductId = document.getElementById(
            "modalProductId"
        );

        const modalProductName = document.getElementById(
            "modalProductName"
        );

        const modalProductPrice = document.getElementById(
            "modalProductPrice"
        );

        const modalProductImage = document.getElementById(
            "modalProductImage"
        );

        const drinkOptions = document.getElementById(
            "drinkOptions"
        );


        // ==============================
        // 5.1. OPEN MODAL
        // ==============================

        document.querySelectorAll("[data-add-product]").forEach(
            function (button) {

                button.addEventListener("click", function () {

                    const productId = button.dataset.productId;

                    const productName = button.dataset.productName;

                    const productPrice = Number(
                        button.dataset.productPrice
                    );

                    const productImage = button.dataset.productImage;

                    const isDrink =
                        button.dataset.isDrink === "true";


                    // Hiển thị thông tin sản phẩm
                    modalProductId.value = productId;

                    modalProductName.textContent = productName;

                    modalProductPrice.textContent =
                        formatVND(productPrice);


                    // Xử lý hình ảnh
                    modalProductImage.hidden = !productImage;

                    modalProductImage.src = productImage || "";

                    modalProductImage.alt = productName;


                    // Ẩn tùy chỉnh đồ uống đối với bánh và đồ ăn
                    drinkOptions.hidden = !isDrink;


                    // Reset số lượng
                    quantityInput.value = 1;


                    // Giá trị mặc định cho sản phẩm
                    document.getElementById("productSize").value = "M";

                    document.getElementById("productSugar").value = "100%";

                    document.getElementById("productIce").value = "50%";

                    document.getElementById("productTopping").value = "Không";


                    // Hiển thị Modal
                    productModal.show();

                });

            }
        );


        // ==============================
        // 5.2. CHANGE QUANTITY
        // ==============================

        document.getElementById(
            "increaseProductQuantity"
        ).addEventListener("click", function () {

            let quantity = Number(quantityInput.value);

            quantityInput.value = Math.min(99, quantity + 1);

        });


        document.getElementById(
            "decreaseProductQuantity"
        ).addEventListener("click", function () {

            let quantity = Number(quantityInput.value);

            quantityInput.value = Math.max(1, quantity - 1);

        });


        // ==============================
        // 5.3. SUBMIT PRODUCT
        // ==============================

        productForm.addEventListener("submit", async function (event) {

            event.preventDefault();

            const submitButton = document.getElementById(
                "addToCartButton"
            );

            const productId = modalProductId.value;

            const isDrink = !drinkOptions.hidden;

            const quantity = Number(quantityInput.value);

            if (!Number.isInteger(quantity) || quantity < 1 || quantity > 99) {

                alert("Số lượng phải từ 1 đến 99.");

                return;

            }


            // Chuẩn bị dữ liệu gửi đến Flask
            const productData = {

                size: isDrink
                    ? document.getElementById("productSize").value
                    : "Không",

                duong: isDrink
                    ? document.getElementById("productSugar").value
                    : "Không",

                da: isDrink
                    ? document.getElementById("productIce").value
                    : "Không",

                topping: isDrink
                    ? document.getElementById("productTopping").value
                    : "Không",

                quantity: quantity

            };


            // Khóa nút trong lúc gửi request
            submitButton.disabled = true;

            submitButton.innerHTML =
                '<span class="spinner-border spinner-border-sm me-2"></span>Đang thêm...';


            try {

                const response = await fetch(
                    `/api/cart/add/${productId}`,
                    {
                        method: "POST",

                        headers: {
                            "Content-Type": "application/json"
                        },

                        body: JSON.stringify(productData)

                    }
                );


                const result = await response.json();

                // Chưa đăng nhập
                if (response.status === 401) {
                    alert(result.error);
                    window.location.href = "/login";
                    return;
                }

                if (!response.ok || !result.success) {
                    throw new Error(
                        result.error || "Không thể thêm sản phẩm."
                    );
                }


                // Cập nhật số lượng giỏ hàng
                updateCartBadge(result.item_count);


                // Đóng Modal
                productModal.hide();


                // Hiển thị thông báo
                showCartToast(
                    `Đã thêm ${quantity} x ${modalProductName.textContent} vào giỏ hàng.`
                );


            } catch (error) {

                alert(error.message);

            } finally {

                submitButton.disabled = false;

                submitButton.innerHTML =
                    '<i class="bi bi-bag-plus me-2"></i>Thêm vào giỏ hàng';

            }

        });

    }

});

document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-password-toggle]");
    if (!toggle) return;
    const input = document.getElementById(toggle.dataset.passwordToggle);
    if (!input) return;
    const showPassword = input.type === "password";
    input.type = showPassword ? "text" : "password";
    toggle.setAttribute("aria-label", showPassword ? "Ẩn mật khẩu" : "Hiện mật khẩu");
    const icon = toggle.querySelector("i");
    if (icon) icon.className = showPassword ? "bi bi-eye-slash" : "bi bi-eye";
});