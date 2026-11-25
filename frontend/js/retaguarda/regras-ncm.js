export async function abrirTelaRegrasNcm(container) {
  container.innerHTML = `
    <div class="max-w-5xl mx-auto bg-white p-6 rounded-xl shadow space-y-5 text-slate-800">
      <div class="flex justify-between items-center border-b pb-3">
        <div>
          <h2 class="text-xl font-bold">Regras Fiscais IBS/CBS por NCM (Anexos LC 214/2025)</h2>
          <p class="text-xs text-slate-500">Classificação automática de reduções de 60% e 100% na importação de XML e no PDV</p>
        </div>
        <button id="btn-reprocessar-ncm" class="px-4 py-2 bg-amber-600 hover:bg-amber-500 text-white rounded font-bold text-xs">
          Aplicar Regras aos Produtos Cadastrados
        </button>
      </div>

      <div class="grid grid-cols-6 gap-2 bg-slate-100 p-3 rounded border text-xs">
        <input id="reg-ncm" placeholder="Prefixo NCM (ex: 1006)" maxlength="8" class="p-2 border rounded bg-white">
        <select id="reg-anexo" class="p-2 border rounded bg-white">
          <option value="ANEXO_I">Anexo I (Cesta Básica - 100%)</option>
          <option value="ANEXO_XV">Anexo XV (Hortifrúti/Ovos - 100%)</option>
          <option value="ANEXO_VII">Anexo VII (Alimentos - 60%)</option>
          <option value="ANEXO_VIII">Anexo VIII (Higiene/Limpeza - 60%)</option>
          <option value="ANEXO_IX">Anexo IX (Agropecuário - 60%)</option>
        </select>
        <input id="reg-desc" placeholder="Descrição (ex: Arroz)" class="p-2 border rounded bg-white">
        <input id="reg-cst" value="200" placeholder="CST (200)" maxlength="3" class="p-2 border rounded bg-white">
        <input id="reg-cclass" value="200001" placeholder="cClassTrib" maxlength="6" class="p-2 border rounded bg-white">
        <div class="flex gap-1">
          <input id="reg-pred" value="100" type="number" step="0.01" placeholder="% Red" class="w-20 p-2 border rounded bg-white">
          <button id="btn-salvar-regra" class="flex-1 bg-sky-600 hover:bg-sky-500 text-white font-bold rounded px-2">Salvar</button>
        </div>
      </div>

      <div class="max-h-96 overflow-y-auto border rounded">
        <table class="w-full text-xs text-left">
          <thead class="bg-slate-200 text-slate-700 sticky top-0">
            <tr>
              <th class="p-2">Prefixo NCM</th>
              <th class="p-2">Anexo LC 214</th>
              <th class="p-2">Descrição</th>
              <th class="p-2">CST</th>
              <th class="p-2">cClassTrib</th>
              <th class="p-2 text-right">% Redução</th>
            </tr>
          </thead>
          <tbody id="tbody-regras-ncm" class="divide-y"></tbody>
        </table>
      </div>
    </div>
  `;

  async function carregarTabela() {
    const res = await fetch("http://localhost:8000/api/v1/retaguarda/regras-ncm");
    const data = await res.json();
    document.getElementById("tbody-regras-ncm").innerHTML = data.regras.map(r => `
      <tr class="hover:bg-slate-50">
        <td class="p-2 font-mono font-bold">${r.ncm_prefixo}</td>
        <td class="p-2 font-semibold text-sky-700">${r.anexo_lc214}</td>
        <td class="p-2">${r.descricao_regra}</td>
        <td class="p-2 font-mono">${r.ibscbs_cst}</td>
        <td class="p-2 font-mono">${r.cclasstrib}</td>
        <td class="p-2 text-right font-bold text-emerald-700">${r.perc_reducao.toFixed(2)}%</td>
      </tr>
    `).join("");
  }

  document.getElementById("btn-salvar-regra").onclick = async () => {
    const payload = {
      ncm_prefixo: document.getElementById("reg-ncm").value,
      anexo_lc214: document.getElementById("reg-anexo").value,
      descricao_regra: document.getElementById("reg-desc").value,
      ibscbs_cst: document.getElementById("reg-cst").value,
      cclasstrib: document.getElementById("reg-cclass").value,
      perc_reducao: parseFloat(document.getElementById("reg-pred").value || "0")
    };
    const res = await fetch("http://localhost:8000/api/v1/retaguarda/regras-ncm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    alert(data.mensagem || data.detail);
    if (res.ok) carregarTabela();
  };

  document.getElementById("btn-reprocessar-ncm").onclick = async () => {
    if (!confirm("Reclassificar todos os produtos cadastrados usando as regras acima?")) return;
    const res = await fetch("http://localhost:8000/api/v1/retaguarda/regras-ncm/reprocessar-produtos", { method: "POST" });
    const data = await res.json();
    alert(data.mensagem);
  };

  carregarTabela();
}
