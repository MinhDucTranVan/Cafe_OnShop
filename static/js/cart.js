document.addEventListener("DOMContentLoaded", function () {

    const cartItems = document.getElementById("cartItems");
    const cartLayout = document.getElementById("cartLayout");
    const cartEmpty = document.getElementById("cartEmpty");

    const subtotalElement = document.getElementById("cartSubtotal");
    const estimatedTotalElement = document.getElementById(
        "cartEstimatedTotal"
    );

    const itemCountElement = document.getElementById("cartItemCount");
    const summaryCountElement = document.getElementById(
        "summaryItemCount"
    );

    const cartBadge = document.getElementById("cartCountBadge");


    // ==============================
    // 1. FORMAT CURRENCY
    // ==============================

    function formatVND(amount) {

        return new Intl.NumberFormat("vi-VN").format(amount) + "đ";

    }


    // ==============================
    // 2. SEND REQUEST TO FLASK
    // ==============================

    async function sendCartRequest(url, data) {

        const response = await fetch(url, {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(data)

        });

        const result = await response.json();

        if (!response.ok || !result.success) {

            throw new Error(
                result.error || "Không thể cập nhật giỏ hàng."
            );

        }

        return result;

    }


    // ==============================
    // 3. UPDATE CART BADGE
    // ==============================

    function updateCartBadge(itemCount) {

        if (!cartBadge) return;

        cartBadge.textContent = itemCount;

        cartBadge.classList.toggle(
            "d-none",
            itemCount === 0
        );

    }


    // ==============================
    // 4. UPDATE CART INTERFACE
    // ==============================

    function updateCartInterface(data) {

        // Cập nhật tổng tiền
        subtotalElement.textContent = data.subtotal_text;

        estimatedTotalElement.textContent = data.subtotal_text;


        // Cập nhật tổng số lượng
        itemCountElement.textContent = `${data.item_count} món`;

        summaryCountElement.textContent = `${data.item_count} món`;


        // Cập nhật số lượng trên thanh điều hướng
        updateCartBadge(data.item_count);


        // Cập nhật từng dòng sản phẩm
        data.items.forEach(function (itemData) {

            const cartItem = Array.from(
                document.querySelectorAll("[data-cart-item]")
            ).find(function (element) {

                return element.dataset.cartKey === itemData.key;

            });

            if (!cartItem) return;


            // Cập nhật số lượng
            const quantityElement = cartItem.querySelector(
                "[data-quantity]"
            );

            quantityElement.textContent = itemData.quantity;


            // Cập nhật thành tiền
            const lineTotalElement = cartItem.querySelector(
                "[data-line-total]"
            );

            lineTotalElement.textContent = formatVND(
                itemData.line_total
            );


            // Cập nhật trạng thái nút tăng giảm
            const decreaseButton = cartItem.querySelector(
                '[data-action="decrease"]'
            );

            const increaseButton = cartItem.querySelector(
                '[data-action="increase"]'
            );

            decreaseButton.disabled = itemData.quantity <= 1;

            increaseButton.disabled = itemData.quantity >= 99;

        });


        // Kiểm tra giỏ hàng trống
        if (data.items.length === 0) {

            cartLayout.hidden = true;

            cartEmpty.hidden = false;

        }

    }


    // ==============================
    // 5. HANDLE CART ACTIONS
    // ==============================

    cartItems.addEventListener("click", async function (event) {

        const button = event.target.closest("[data-action]");

        if (!button) return;

        const cartItem = button.closest("[data-cart-item]");

        if (!cartItem) return;

        const action = button.dataset.action;

        const key = cartItem.dataset.cartKey;


        // Không xử lý khi dòng sản phẩm đang được cập nhật
        if (cartItem.dataset.processing === "true") return;

        cartItem.dataset.processing = "true";


        // Khóa các nút của sản phẩm trong lúc gửi request
        const actionButtons = cartItem.querySelectorAll(
            "[data-action]"
        );

        actionButtons.forEach(function (item) {
            item.disabled = true;
        });


        try {

            let result;


            // ==============================
            // REMOVE PRODUCT
            // ==============================

            if (action === "remove") {

                result = await sendCartRequest(
                    "/api/cart/remove",
                    { key: key }
                );

                cartItem.remove();

            }


            // ==============================
            // UPDATE QUANTITY
            // ==============================

            else if (
                action === "increase" ||
                action === "decrease"
            ) {

                const quantityElement = cartItem.querySelector(
                    "[data-quantity]"
                );

                let quantity = Number(
                    quantityElement.textContent
                );

                if (action === "increase") {

                    quantity++;

                } else {

                    quantity--;

                }

                quantity = Math.max(1, Math.min(99, quantity));


                result = await sendCartRequest(
                    "/api/cart/update",
                    {
                        key: key,
                        quantity: quantity
                    }
                );

            }


            // Cập nhật giao diện khi Flask trả kết quả thành công
            updateCartInterface(result);

        }

        catch (error) {

            alert(error.message);

        }

        finally {

            if (cartItem.isConnected) {

                delete cartItem.dataset.processing;

                actionButtons.forEach(function (item) {
                    item.disabled = false;
                });

                const quantity = Number(
                    cartItem.querySelector("[data-quantity]").textContent
                );

                cartItem.querySelector(
                    '[data-action="decrease"]'
                ).disabled = quantity <= 1;

                cartItem.querySelector(
                    '[data-action="increase"]'
                ).disabled = quantity >= 99;

            }

        }

    });

});