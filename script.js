document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("completeForm");
    if (!form) return;

    const finalInput = document.getElementById("final_km");
    const tollInput = document.getElementById("toll");
    const arrivalNote = document.getElementById("arrivalNote");
    const distanceValue = document.getElementById("distanceValue");
    const fuelValue = document.getElementById("fuelValue");
    const tollValue = document.getElementById("tollValue");
    const totalValue = document.getElementById("totalValue");
    const completeButton = document.getElementById("completeButton");

    const initialKm = Number(form.dataset.initialKm);
    const fuelRate = 10;
    let arrivalSaved = arrivalNote.textContent.includes("Arrival recorded:");
    let arrivalRequest = null;

    const money = value => "₹" + value.toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });

    function updateEstimate() {
        const finalKm = Number(finalInput.value);
        const toll = Number(tollInput.value);
        const validFinal = finalInput.value !== "" &&
            Number.isFinite(finalKm) && finalKm >= initialKm;
        const validToll = tollInput.value === "" ||
            (Number.isFinite(toll) && toll >= 0);

        if (!validFinal) {
            distanceValue.textContent = "— KM";
            fuelValue.textContent = money(0);
            totalValue.textContent = money(Math.max(0, Number.isFinite(toll) ? toll : 0));
            tollValue.textContent = money(Math.max(0, Number.isFinite(toll) ? toll : 0));
            return;
        }

        const distance = finalKm - initialKm;
        const fuel = distance * fuelRate;
        const tollAmount = validToll ? Math.max(0, toll || 0) : 0;

        distanceValue.textContent = distance.toLocaleString("en-IN", {
            maximumFractionDigits: 2
        }) + " KM";
        fuelValue.textContent = money(fuel);
        tollValue.textContent = money(tollAmount);
        totalValue.textContent = money(fuel + tollAmount);
    }

    async function saveArrival() {
        if (arrivalSaved) return true;
        if (arrivalRequest) return arrivalRequest;
        if (!finalInput.value || !finalInput.checkValidity()) return false;

        arrivalRequest = (async () => {
            try {
                const response = await fetch("/record-final", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ final_km: finalInput.value })
                });
                const result = await response.json();

                if (!response.ok || !result.success) {
                    arrivalNote.textContent = result.message || "Could not save arrival time.";
                    arrivalNote.classList.add("error-note");
                    return false;
                }

                arrivalSaved = true;
                arrivalNote.textContent = "✓ Arrival recorded: " + result.arrival;
                return true;
            } catch {
                arrivalNote.textContent = "Could not save arrival time. Check that the local app is running.";
                return false;
            } finally {
                arrivalRequest = null;
            }
        })();

        return arrivalRequest;
    }

    // Save the arrival timestamp when the user finishes entering the final reading.
    finalInput.addEventListener("blur", async () => {
        updateEstimate();
        if (finalInput.value && finalInput.checkValidity()) {
            await saveArrival();
        }
    });

    finalInput.addEventListener("input", updateEstimate);
    tollInput.addEventListener("input", updateEstimate);

    form.addEventListener("submit", async event => {
        event.preventDefault();

        if (!finalInput.reportValidity() || !tollInput.reportValidity()) return;

        const finalKm = Number(finalInput.value);
        const toll = Number(tollInput.value);

        if (finalKm < initialKm) {
            alert("Final KM cannot be less than initial KM.");
            finalInput.focus();
            return;
        }
        if (!Number.isFinite(toll) || toll < 0) {
            alert("Toll charge must be a valid non-negative amount.");
            tollInput.focus();
            return;
        }

        completeButton.disabled = true;
        completeButton.textContent = "SAVING JOURNEY...";

        const saved = await saveArrival();
        if (!saved) {
            completeButton.disabled = false;
            completeButton.innerHTML = 'COMPLETE JOURNEY <span>✓</span>';
            alert("Arrival time could not be saved. Please try again.");
            return;
        }

        // Normal form submission saves toll and marks the trip completed.
        form.submit();
    });

    updateEstimate();
});
