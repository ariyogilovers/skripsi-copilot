import { brandConfig, formatIdr } from "@/config/brand.config";

export default function HomePage() {
  const { brand, pricingPlans, creditRules } = brandConfig;

  return (
    <>
      <header className="topbar">
        <div className="container topbar-inner">
          <div className="brand-mark">{brand.name}</div>
          <span className="ethics-pill">{brand.ethicsBadge}</span>
        </div>
      </header>

      <main className="container">
        <section className="hero">
          <span className="ethics-pill">{brand.tagline}</span>
          <h1>Rapikan Skripsi Sesuai Pedoman Kampus, Lebih Cepat dan Tetap 100% Karya Sendiri</h1>
          <p>{brand.shortDescription}</p>
          <div className="slot-note">
            Placeholder Landing Page Hari 1 — siap diisi copywriting &amp; visual final Maudy.
          </div>
        </section>

        <section className="section" id="pricing">
          <h2 className="section-title">Paket Kredit Transparan (Anti-Boncos)</h2>
          <p className="section-sub">
            Semua nama brand, paket harga, dan kuota FUP di bawah ini membaca langsung dari{" "}
            <code>config/brand.config.json</code>.
          </p>
          <div className="pricing-grid">
            {pricingPlans.map((plan) => (
              <article
                key={plan.code}
                className={`card ${plan.recommended ? "card-recommended" : ""}`}
              >
                <span className="badge">{plan.badge}</span>
                <h3>{plan.name}</h3>
                <div className="price">{formatIdr(plan.priceIdr)}</div>
                <div className="meta">
                  {plan.billingLabel} &bull; {plan.creditsQuota} kredit (FUP {plan.dailyFairUseCap}
                  /hari)
                </div>
                <ul className="highlights">
                  {plan.highlights.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </section>

        <section className="section" id="credit-rules">
          <h2 className="section-title">Aturan Pemakaian Kredit per Fitur</h2>
          <p className="section-sub">
            Setiap aksi memeriksa saldo kredit &amp; batas pemakaian wajar harian (FUP) sebelum
            dijalankan.
          </p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Fitur</th>
                  <th>Biaya Kredit</th>
                  <th>Satuan</th>
                  <th>Catatan FUP</th>
                </tr>
              </thead>
              <tbody>
                {creditRules.map((rule) => (
                  <tr key={rule.featureCode}>
                    <td>
                      <strong>{rule.label}</strong>
                    </td>
                    <td>{rule.costCredits} kredit</td>
                    <td>{rule.unit}</td>
                    <td>{rule.fupNote}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </main>

      <footer>
        <div className="container">
          <strong>{brand.name}</strong> &mdash; {brand.ethicsBadge}. Dukungan:{" "}
          {brand.supportEmail}.
        </div>
      </footer>
    </>
  );
}
