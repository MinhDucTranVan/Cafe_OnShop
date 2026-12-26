document.addEventListener("DOMContentLoaded", function () {

    const filterButtons = document.querySelectorAll(
        "[data-order-filter]"
    );

    const orderCards = document.querySelectorAll(
        "[data-order-card]"
    );

    const emptyMessage = document.getElementById(
        "historyFilterEmpty"
    );


    if (!filterButtons.length || !orderCards.length) {
        return;
    }


    filterButtons.forEach(function (button) {

        button.addEventListener("click", function () {

            const selectedStatus = button.dataset.orderFilter;

            // Đổi tab đang được chọn
            filterButtons.forEach(function (item) {

                item.classList.remove("active");

            });

            button.classList.add("active");


            let visibleCount = 0;


            // Lọc đơn hàng
            orderCards.forEach(function (card) {

                const status = card.dataset.status;

                const shouldShow =
                    selectedStatus === "all" ||
                    selectedStatus === status;

                card.hidden = !shouldShow;

                if (shouldShow) {
                    visibleCount++;
                }

            });


            // Hiển thị thông báo nếu không tìm thấy đơn
            if (emptyMessage) {

                emptyMessage.hidden = visibleCount > 0;

            }

        });

    });

});