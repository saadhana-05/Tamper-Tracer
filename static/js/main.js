// static/js/main.js
document.addEventListener("DOMContentLoaded", function () {
  const fileInput = document.getElementById("fileInput");
  const uploadBtn = document.getElementById("uploadBtn");
  const loading = document.getElementById("loading");
  const resultDiv = document.getElementById("result");
  const resultCards = document.getElementById("resultCards");

  uploadBtn.addEventListener("click", async () => {
    if (!fileInput.files || fileInput.files.length === 0) {
      alert("Please pick a file to upload (png/jpg/pdf).");
      return;
    }

    const file = fileInput.files[0];
    const form = new FormData();
    form.append("file", file);

    loading.classList.remove("hidden");
    resultDiv.classList.add("hidden");
    resultCards.innerHTML = "";

    try {
      const resp = await fetch("/verify", {
        method: "POST",
        body: form
      });
      const data = await resp.json();
      loading.classList.add("hidden");
      if (resp.ok) {
        resultDiv.classList.remove("hidden");
        for (const r of data.results) {
          const card = document.createElement("div");
          card.className = "result-card";
          card.innerHTML = `
            <div class="result-left">
              <img class="heatmap" src="/uploads/${r.ela_heatmap}" alt="heatmap" />
              <div class="small">ELA Score: ${r.ela_score.toFixed(2)}</div>
            </div>
            <div class="result-right">
              <h3>${r.verdict}</h3>
              <div class="small">Authenticity Score: ${r.authenticity_score}</div>
              <div class="small">OCR Confidence: ${r.ocr_confidence}</div>
              <div style="margin-top:8px;">
                <strong>Reasons:</strong>
                <ul id="reasons"></ul>
              </div>
            </div>
          `;
          const ul = card.querySelector("#reasons");
          if (r.reasons && r.reasons.length > 0) {
            r.reasons.forEach(rr => {
              const li = document.createElement("li");
              li.textContent = rr;
              ul.appendChild(li);
            });
          } else {
            const li = document.createElement("li");
            li.textContent = "No issues detected.";
            ul.appendChild(li);
          }
          resultCards.appendChild(card);
        }
      } else {
        alert(data.error || "Server error");
      }
    } catch (e) {
      loading.classList.add("hidden");
      alert("Upload failed: " + e);
    }
  });
});
