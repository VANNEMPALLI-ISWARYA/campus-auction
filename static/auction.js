document.addEventListener("DOMContentLoaded", () => {
    const bidForm = document.getElementById("bid-form");
    if(bidForm){
        bidForm.addEventListener("submit", (e)=>{
            const amount = bidForm.querySelector("input[name='amount']").value;
            if(!amount || parseFloat(amount)<=0){
                e.preventDefault();
                alert("Enter a valid amount greater than 0");
            }
        });
    }
});
document.addEventListener("DOMContentLoaded", () => {
    const bidForm = document.getElementById("bid-form");

    if(bidForm){
        bidForm.addEventListener("submit", async (e)=>{
            e.preventDefault();
            const formData = new FormData(bidForm);
            const response = await fetch("/place_bid", {
                method: "POST",
                body: formData
            });
            const result = await response.json();
            if(result.success){
                alert(result.message); // popup confirmation
                // reload the page to show updated bid
                window.location.reload();
            } else {
                alert(result.message);
            }
        });
    }
});
