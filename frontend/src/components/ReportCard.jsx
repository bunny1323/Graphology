import { useState } from "react";
import toast from "react-hot-toast";
import { Check, Copy, Download, Loader2 } from "lucide-react";
import client from "../api/client";

const titleCase = (value = "") =>
  String(value).replace(/_/g, " ").replace(/\b\w/g, (letter) => letter.toUpperCase());

const confidenceRank = { high: 3, medium: 2, low: 1 };

const DISCLAIMER =
  "Graphology is a traditional interpretive practice, not scientifically validated. This report is for self-reflection and entertainment only, not diagnosis or financial, health, or relationship advice.";

const DIMENSION_PALETTE = [
  "#7c3aed",
  "#2563eb",
  "#0891b2",
  "#059669",
  "#d97706",
  "#db2777",
  "#9333ea",
];

const TRAIT_SIGNALS_EXTRA = [
  "Persistence",
  "Communication",
  "Initiative",
  "Practical Thinking",
  "Discipline",
];

const GROWTH_PLAN_WEEKS = [
  ["Week 1 · Clarity", "Name one pattern you notice and one situation where it helps."],
  ["Week 2 · Expression", "Practice communicating one need, boundary, or idea more directly."],
  ["Week 3 · Momentum", "Choose one mindful action from your lowest-scoring dimension and repeat it three times."],
  ["Week 4 · Review", "Write what changed, what did not, and what you want to keep testing."],
];

const ReportSection = ({ title, subtitle, children, className = "" }) => (
  <section
    className={`overflow-hidden rounded-2xl ${className}`}
    style={{
      background: "rgba(255,255,255,0.035)",
      border: "1px solid rgba(167,139,250,0.18)",
      boxShadow: "0 16px 40px rgba(0,0,0,0.14)",
    }}
  >
    <div style={{ background: "linear-gradient(135deg, rgba(76,29,149,0.92), rgba(30,64,175,0.82))", padding: "18px 20px" }}>
      <h2 className="text-xl font-bold" style={{ color: "#fff" }}>{title}</h2>
      {subtitle && <p className="mt-1 text-sm" style={{ color: "#ede9fe" }}>{subtitle}</p>}
    </div>
    <div className="p-5 sm:p-7" style={{ color: "#d1c4df" }}>{children}</div>
  </section>
);

const ReportText = ({ children, className = "" }) => (
  <p className={`text-sm leading-7 ${className}`} style={{ color: "#d1c4df" }}>{children}</p>
);

const ReportLabel = ({ children }) => (
  <h3 className="mt-5 mb-2 text-sm font-bold uppercase tracking-wider" style={{ color: "#a78bfa" }}>{children}</h3>
);

const DimensionPoint = ({ label, value, accent }) => (
  <div
    className="rounded-xl p-4"
    style={{
      background: `linear-gradient(135deg, ${accent}18, rgba(255,255,255,0.035))`,
      border: `1px solid ${accent}45`,
      boxShadow: `0 8px 24px ${accent}12`,
    }}
  >
    <p className="text-sm font-bold" style={{ color: accent }}>{label}</p>
    <p className="mt-2 text-sm leading-7" style={{ color: "#d1c4df" }}>{value || "Not available."}</p>
  </div>
);

const ProfileRadar = ({ dimensions }) => {
  const items = dimensions.slice(0, 7);
  if (!items.length) return null;
  const cx = 110;
  const cy = 95;
  const radius = 64;
  const count = items.length;

  const polygonPoints = (scaleFn) =>
    items
      .map((item, index) => {
        const angle = Math.PI / 2 - (2 * Math.PI * index) / count;
        const r = radius * scaleFn(item);
        return `${(cx + r * Math.cos(angle)).toFixed(1)},${(cy - r * Math.sin(angle)).toFixed(1)}`;
      })
      .join(" ");

  return (
    <div className="mt-5 flex flex-col items-center">
      <svg width="220" height="190" viewBox="0 0 220 190" role="img" aria-label="Profile Radar">
        {items.map((item, index) => {
          const angle = Math.PI / 2 - (2 * Math.PI * index) / count;
          const x = cx + radius * Math.cos(angle);
          const y = cy - radius * Math.sin(angle);
          return (
            <line
              key={item.key || index}
              x1={cx}
              y1={cy}
              x2={x}
              y2={y}
              stroke="rgba(255,255,255,0.16)"
              strokeWidth="1"
            />
          );
        })}
        <polygon points={polygonPoints(() => 1)} fill="none" stroke="rgba(255,255,255,0.22)" strokeWidth="1" />
        <polygon
          points={polygonPoints((item) => Math.max(0, Math.min(100, item.score || 0)) / 100)}
          fill="rgba(167,139,250,0.28)"
          stroke="#a78bfa"
          strokeWidth="2"
        />
        <text x={cx} y="180" textAnchor="middle" fill="#9ca3af" fontSize="9" letterSpacing="1">
          PROFILE RADAR
        </text>
      </svg>
    </div>
  );
};

const dimensionContextText = (dimension) => {
  if (dimension.detailed_explanation) {
    return dimension.detailed_explanation;
  }
  const evidence = (dimension.evidence || []).slice(0, 3).join(", ") || "only limited visible cues";
  return (
    `Putting this into context. ${dimension.label} is best read as a pattern of emphasis in this sample, ` +
    `not as a permanent description of your personality. The visible cues may become more noticeable ` +
    `when you are working under familiar conditions, and less noticeable when your pace, purpose, tool, ` +
    `or writing environment changes. This is why the interpretation uses language such as may, suggests, ` +
    `and tends to. The evidence connected with this dimension includes ${evidence}. ` +
    `A useful next step is to compare the description with two or three real situations: one where the pattern ` +
    `helped you, one where it created friction, and one where it was not present at all. That comparison ` +
    `makes the report more personal and more balanced than accepting a score on its own. Keep the part that ` +
    `creates a practical choice, question the part that feels too broad, and remember that a lower score is ` +
    `an invitation to explore a different response rather than evidence of a flaw.`
  );
};

const ReportCard = ({ report, sampleUrl = null, name = "" }) => {
  const [copied, setCopied] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");

  const observations = report?.observations ?? [];
  const assessableObservations = observations.filter(
    ({ assessability }) => assessability !== "not_assessable",
  );
  const assessableCount = assessableObservations.length;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(report, null, 2));
      setCopied(true);
      toast.success("Observation JSON copied.");
      setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error("Could not copy the JSON. Please try again.");
    }
  };

  const handleDownload = async () => {
    setDownloading(true);
    setError("");
    try {
      let imageBase64 = null;
      if (sampleUrl) {
        const blob = await (await fetch(sampleUrl)).blob();
        imageBase64 = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result);
          reader.onerror = reject;
          reader.readAsDataURL(blob);
        });
      }
      const response = await client.post(
        "/api/report/pdf",
        { report, image_base64: imageBase64 },
        { responseType: "blob" },
      );
      const url = URL.createObjectURL(response.data);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "Handwriting_Observation_Report.pdf";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch {
      setError("Could not generate the PDF. Please try again.");
    } finally {
      setDownloading(false);
    }
  };

  const profile = report?.profile_snapshot;
  const summary = report?.report_summary;
  const dimensions = profile?.dimensions || [];
  const assessmentItems = Object.entries(report?.image_assessment || {});
  const highestStrengths = [...(summary?.top_strengths || [])]
    .sort((left, right) => (confidenceRank[right.confidence] || 0) - (confidenceRank[left.confidence] || 0))
    .slice(0, 5);
  const traitSignals = [
    ...dimensions.map((d) => d.label),
    ...TRAIT_SIGNALS_EXTRA,
  ].slice(0, 12);
  const lowestDimensions = [...dimensions]
    .sort((left, right) => (left.score ?? 0) - (right.score ?? 0))
    .slice(0, 4);

  return (
    <div
      className="overflow-hidden rounded-2xl"
      style={{
        background: "linear-gradient(180deg, rgba(18,15,35,0.98), rgba(10,10,20,0.98))",
        border: "1px solid rgba(255,255,255,0.08)",
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 p-4" style={{ background: "#111827" }}>
        <div>
          <p className="text-xs font-bold tracking-widest" style={{ color: "#9fe4f4" }}>INKSIGHT</p>
          <p className="mt-1 text-sm font-semibold" style={{ color: "#fff" }}>PDA Graphology Analysis Report</p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={handleCopy}
            className="flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs"
            style={{ border: "1px solid rgba(255,255,255,0.18)", color: "#c4b5fd", background: "transparent" }}
          >
            {copied ? <Check size={13} /> : <Copy size={13} />}{copied ? "Copied" : "Copy JSON"}
          </button>
          <button
            type="button"
            onClick={handleDownload}
            disabled={downloading}
            className="flex items-center gap-1.5 rounded-lg px-3 py-2 text-xs"
            style={{ background: "#6d28d9", border: "1px solid #8b5cf6", color: "#fff", opacity: downloading ? 0.7 : 1 }}
          >
            {downloading ? <Loader2 size={13} className="animate-spin" /> : <Download size={13} />}
            {downloading ? "Preparing..." : "Download PDF"}
          </button>
        </div>
      </div>

      {error && <p className="m-4 text-xs" style={{ color: "#f87171" }}>{error}</p>}

      {/* Header banner image - full content, full width, slightly compressed height */}
      <div className="w-full mb-6 px-4 sm:px-7">
        <img
          src="/assets/header.jpeg"
          alt="Graphology Analysis Report Header"
          className="w-full rounded-xl"
          style={{
            aspectRatio: "2480 / 700",
            objectFit: "fill",
            border: "1px solid rgba(255,255,255,0.08)",
            background: "rgba(255,255,255,0.02)",
          }}
        />
      </div>

      <div className="flex flex-col gap-7 p-4 sm:p-7">
        <p className="text-xs" style={{ color: "#6b7280" }}>
          Inksight · Your handwriting, interpreted as a mirror for reflection.
        </p>

        {/* Overview section matching PDF page 2-3 */}
        <ReportSection
          title="Handwriting Insight Report"
          subtitle={`Discover your patterns. Understand your strengths. Choose your next step. Schema ${report?.schema_version || "2.1"} · ${new Date().toLocaleDateString("en-GB", { day: "2-digit", month: "long", year: "numeric" })}${name ? ` · ${name}` : ""}`}
        >
          {name && <ReportText className="mb-3">Prepared for {name}</ReportText>}

          {sampleUrl && (
            <>
              <img
                src={sampleUrl}
                alt="Submitted handwriting sample"
                className="mx-auto w-full rounded-xl object-contain"
                style={{
                  maxHeight: 520,
                  background: "rgba(255,255,255,0.03)",
                  border: "1px solid rgba(167,139,250,0.24)",
                }}
              />
              <ReportLabel>Visible Cues in This Image</ReportLabel>
              <div className="overflow-x-auto rounded-lg" style={{ border: "1px solid rgba(103,232,249,0.2)" }}>
                <table className="w-full text-left text-xs">
                  <thead style={{ background: "rgba(14,116,144,0.28)", color: "#9fe4f4" }}>
                    <tr>
                      <th className="p-3">Visible cue</th>
                      <th className="p-3">Observed value</th>
                      <th className="p-3">Evidence note</th>
                    </tr>
                  </thead>
                  <tbody>
                    {assessableObservations.slice(0, 6).map((item) => (
                      <tr
                        key={item.feature_id}
                        style={{
                          background: "rgba(255,255,255,0.025)",
                          color: "#d1c4df",
                          borderTop: "1px solid rgba(103,232,249,0.12)",
                        }}
                      >
                        <td className="p-3 font-semibold">{item.feature_name}</td>
                        <td className="p-3">{titleCase(item.observed_value)}</td>
                        <td className="p-3">{item.evidence?.description || "No evidence description was returned for this cue."}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}

          <ReportLabel>Image Assessment</ReportLabel>
          <div className="grid gap-2 sm:grid-cols-2">
            {assessmentItems.map(([key, value]) => (
              <div
                key={key}
                className="rounded-lg p-3"
                style={{ background: "rgba(255,255,255,0.035)", border: "1px solid rgba(255,255,255,0.08)" }}
              >
                <p className="text-xs font-bold" style={{ color: "#8b82a6" }}>{titleCase(key)}</p>
                <p className="mt-1 text-sm" style={{ color: "#e5e7eb" }}>{value}</p>
              </div>
            ))}
          </div>

          {summary && (
            <>
              <ReportLabel>Report at a Glance</ReportLabel>
              <div className="grid gap-2 sm:grid-cols-3">
                {[
                  ["70", "Features reviewed"],
                  [String(assessableCount), "Visually assessable"],
                  [summary?.method_confidence?.confidence || "low", "Overall coverage"],
                ].map(([value, label]) => (
                  <div
                    key={label}
                    className="rounded-lg p-4 text-center"
                    style={{ background: "rgba(124,58,237,0.13)", border: "1px solid rgba(196,181,253,0.28)" }}
                  >
                    <p className="text-2xl font-bold" style={{ color: "#c4b5fd" }}>{value}</p>
                    <p className="mt-1 text-xs font-bold uppercase" style={{ color: "#d1c4df" }}>{label}</p>
                  </div>
                ))}
              </div>

              {highestStrengths.length > 0 && (
                <>
                  <ReportLabel>Top 5 Highest-Confidence Strengths</ReportLabel>
                  <div className="flex flex-col gap-2">
                    {highestStrengths.map((item, index) => (
                      <div
                        key={item.title}
                        className="flex gap-3 rounded-lg p-3"
                        style={{ background: "rgba(255,255,255,0.035)", border: "1px solid rgba(255,255,255,0.08)" }}
                      >
                        <span className="text-sm font-bold" style={{ color: "#c4b5fd" }}>{index + 1}</span>
                        <div className="text-sm leading-6">
                          <p style={{ color: "#e5e7eb" }}>
                            <b>{item.title}</b> · {item.description}
                          </p>
                          {item.evidence?.[0] && (
                            <p className="mt-1 text-xs" style={{ color: "#9ca3af" }}>
                              Why we see it: {item.evidence[0]}
                            </p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </>
              )}

              <ReportText className="mt-5">
                This one-page overview is a concise starting point. The following pages explain the evidence, limitations, actions, and all 70 visual observations in detail.
              </ReportText>
            </>
          )}
        </ReportSection>

        {profile && summary && (
          <>
            {/* Begin With Awareness (PDF page 4) */}
            <ReportSection
              title="Begin With Awareness"
              subtitle="A reflective report is most useful when it becomes a choice, not a label."
            >
              <div className="grid gap-3 sm:grid-cols-2">
                {[
                  ["01 Observe", "Notice the visible pattern before assigning meaning."],
                  ["02 Reflect", "Ask what feels familiar, useful, or incomplete."],
                  ["03 Apply", "Turn one insight into a small experiment."],
                  ["04 Choose", "Keep what helps and leave what does not fit."],
                ].map(([title, text]) => (
                  <div
                    key={title}
                    className="rounded-lg p-4"
                    style={{ background: "rgba(124,58,237,0.12)", border: "1px solid rgba(167,139,250,0.16)" }}
                  >
                    <p className="font-bold" style={{ color: "#e5e7eb" }}>{title}</p>
                    <p className="mt-1 text-sm leading-6" style={{ color: "#c4b5d4" }}>{text}</p>
                  </div>
                ))}
              </div>
              <ReportLabel>A Note on Interpretation</ReportLabel>
              <ReportText>{DISCLAIMER}</ReportText>
              <ReportLabel>How to Read Your Report</ReportLabel>
              <ReportText>
                Read the score beside the language and evidence. A low score is not a flaw; it is a possible area for curiosity, practice, or a different context.
              </ReportText>
            </ReportSection>

            {/* Your Handwriting (PDF page 5) */}
            <ReportSection
              title="Your Handwriting"
              subtitle="The image is the source. The interpretation stays grounded in what is visible."
            >
              <ReportLabel>Primary Visible Cues</ReportLabel>
              <ReportText>
                {summary?.method_confidence?.method ||
                  "The report uses visible letter forms, spacing, alignment, stroke patterns, and page organization."}
              </ReportText>
              <ReportText className="mt-4">
                The detailed visual observations are retained in the analysis payload and are used as the evidence base for the profile below.
              </ReportText>
              <ReportText className="mt-4">
                A handwriting sample contains several layers at once: the form of individual letters, the rhythm between letters and words, the relationship between lines, and the way the page is used as a visual field. No single mark should carry the whole interpretation. The report combines multiple visible cues and keeps uncertain features qualified, so you can see both what the image can support and where your own lived experience remains the stronger source of truth.
              </ReportText>
              <ReportLabel>Image Quality and Sample Sufficiency</ReportLabel>
              <ReportText>
                The quality labels on the cover describe how much of the uploaded sample was available for visual review. Where a cue was not clear, the profile uses cautious language rather than certainty.
              </ReportText>
              <ReportText className="mt-4">
                For the most useful future comparison, write a similar passage in ordinary conditions, using the same type of pen and a comfortable pace. Comparing samples over time can reveal which observations are stable and which belonged to a particular moment. This report supports that curiosity; it does not replace context, conversation, or professional guidance.
              </ReportText>
            </ReportSection>

            {/* Profile Snapshot (PDF page 6-7) */}
            <ReportSection
              title="Profile Snapshot"
              subtitle="Seven dimensions, one overall quotient, and two useful anchors."
            >
              <div className="grid gap-3">
                {dimensions.map((dimension, index) => (
                  <div
                    key={dimension.key}
                    className="flex items-center justify-between rounded-lg px-4 py-2.5 text-sm"
                    style={{ background: "rgba(255,255,255,0.035)", border: "1px solid rgba(255,255,255,0.08)" }}
                  >
                    <span className="font-semibold" style={{ color: "#e5e7eb" }}>{dimension.label}</span>
                    <span style={{ color: DIMENSION_PALETTE[index % DIMENSION_PALETTE.length] }} className="font-bold">
                      {dimension.score}/100
                    </span>
                  </div>
                ))}
              </div>
              <div
                className="mt-6 rounded-lg p-4 text-center"
                style={{ background: "rgba(124,58,237,0.14)", border: "1px solid rgba(196,181,253,0.24)" }}
              >
                <p className="text-xs font-bold uppercase tracking-wider" style={{ color: "#d1c4df" }}>
                  Overall Quotient
                </p>
                <p className="mt-1 text-3xl font-bold" style={{ color: "#c4b5fd" }}>{profile.overall_score}/100</p>
              </div>
              <ReportText className="mt-4">
                Strongest focus: {profile.strongest_focus} · Growth focus: {profile.growth_focus}
              </ReportText>

              <ReportLabel>Dimension Comparison</ReportLabel>
              <div className="grid gap-3">
                {dimensions.map((dimension, index) => (
                  <div key={`bar-${dimension.key}`}>
                    <div className="flex justify-between text-xs font-semibold">
                      <span>{dimension.label}</span>
                      <span>{dimension.score}</span>
                    </div>
                    <div className="mt-1.5 h-2 rounded-full" style={{ background: "rgba(255,255,255,0.1)" }}>
                      <div
                        className="h-full rounded-full"
                        style={{
                          width: `${dimension.score}%`,
                          background: DIMENSION_PALETTE[index % DIMENSION_PALETTE.length],
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              <ProfileRadar dimensions={dimensions} />

              <ReportText className="mt-4 text-xs" style={{ color: "#9ca3af" }}>
                The quotient is the rounded mean of the seven dimension scores. The bars show relative emphasis in this sample; they are not grades, diagnoses, or fixed personality limits.
              </ReportText>
            </ReportSection>

            {/* Personality Dashboard (PDF page 8) */}
            <ReportSection title="Personality Dashboard" subtitle={profile.one_line_profile}>
              <ReportText>
                <b>{profile.archetype}</b>
                <br />
                {profile.archetype_tagline}
              </ReportText>
              <ReportLabel>Trait Signals</ReportLabel>
              <div className="flex flex-wrap gap-2">
                {traitSignals.map((signal) => (
                  <span
                    key={signal}
                    className="rounded-full px-3 py-1 text-xs"
                    style={{
                      background: "rgba(124,58,237,0.16)",
                      color: "#c4b5fd",
                      border: "1px solid rgba(167,139,250,0.2)",
                    }}
                  >
                    {signal}
                  </span>
                ))}
              </div>
              <ReportText className="mt-5">
                Your profile is a conversation starter: it may describe tendencies in this sample, not the limits of who you are.
              </ReportText>
              <ReportText className="mt-4">
                Read the dashboard as a landscape rather than a leaderboard. Stronger dimensions may show where a familiar response is already available to you; the growth focus may show where a smaller, more deliberate experiment could add flexibility. People use different dimensions at different times, so the most valuable insight is often the contrast between two scores and the situation that brings that contrast out.
              </ReportText>
            </ReportSection>

            {/* Know Your X-Factor (PDF page 9) */}
            <ReportSection
              title="Know Your X-Factor"
              subtitle="Three high-scoring signals that may be useful when you choose your next step."
            >
              {dimensions.slice(0, 3).map((d) => (
                <div
                  key={d.key}
                  className="mb-4 rounded-lg p-4 last:mb-0"
                  style={{ background: "rgba(255,255,255,0.035)", border: "1px solid rgba(255,255,255,0.08)" }}
                >
                  <ReportText><b>{d.label} · {d.score}/100</b></ReportText>
                  <ReportText className="mt-2">
                    What your profile suggests: {d.essence}
                    <br />
                    Make it useful: {d.next_move}
                  </ReportText>
                </div>
              ))}
            </ReportSection>

            {/* Seven Dimension Sections (PDF pages 10-23) */}
            {dimensions.map((dimension) => (
              <ReportSection
                key={dimension.key}
                title={dimension.label}
                subtitle={`${dimension.score}/100 · ${dimension.core_style}`}
              >
                <div className="grid gap-3 sm:grid-cols-2">
                  <DimensionPoint label="Score" value={`${dimension.score}/100`} accent="#a78bfa" />
                  <DimensionPoint label="What your profile suggests" value={dimension.essence} accent="#c4b5fd" />
                  <DimensionPoint label="Strength" value={dimension.strength} accent="#9fe4f4" />
                  <DimensionPoint label="Watch for" value={dimension.blind_spot} accent="#f5c2d7" />
                  <DimensionPoint label="Growth shift" value={dimension.growth_shift} accent="#f0abfc" />
                  <DimensionPoint label="Core style" value={dimension.core_style} accent="#a7f3d0" />
                  <DimensionPoint label="Mindful action" value={dimension.mindful_action} accent="#bae6fd" />
                  <DimensionPoint
                    label="Reflection"
                    value="Which part of this interpretation matches your lived experience, and which part does not?"
                    accent="#fde68a"
                  />
                  <DimensionPoint label="Next move" value={dimension.next_move} accent="#86efac" />
                </div>

                <ReportText className="mt-5">{dimensionContextText(dimension)}</ReportText>

                <ReportLabel>How We Reached This Insight</ReportLabel>
                <ReportText>{dimension.cue_note}</ReportText>
                <ReportText className="mt-3">
                  A practical reading: this dimension describes a possible pattern in how you approach situations. Context, mood, writing conditions, and deliberate writing style can all influence what is visible.
                </ReportText>
                <ReportText className="mt-3">
                  {(dimension.evidence || []).slice(0, 4).join(" · ") || "No single cue was strong enough to summarize."}
                </ReportText>
              </ReportSection>
            ))}

            {/* 30-Day Growth Plan (PDF page 24) */}
            <ReportSection
              title="30-Day Growth Plan"
              subtitle="Small experiments create better information than fixed labels."
            >
              {GROWTH_PLAN_WEEKS.map(([week, textValue]) => (
                <div key={week} className="mb-4 last:mb-0">
                  <ReportText>
                    <b>{week}</b>
                    <br />
                    {textValue}
                  </ReportText>
                </div>
              ))}
            </ReportSection>

            {/* Graphology Story (PDF page 25) */}
            <ReportSection
              title="Graphology Story"
              subtitle="A narrative summary of the profile, written as a possibility rather than a verdict."
            >
              <ReportText>{profile.one_line_profile}</ReportText>
              <ReportText className="mt-4">
                The strongest patterns may show where your current habits create ease. The lower patterns are not weaknesses; they may simply point to places where a different practice could help.
              </ReportText>
              <ReportText className="mt-4">
                The useful question is not whether every sentence is true. It is whether one sentence gives you a better choice in real life.
              </ReportText>
              <ReportText className="mt-4">
                Across the report, the most reliable thread is the invitation to compare the language with your own experience. Keep the observations that create clarity, and treat the rest as prompts for further reflection.
              </ReportText>
              <ReportText className="mt-4">
                A reflective reading becomes more useful when it ends in a testable choice. Notice the setting in which a pattern appears, name the result you want, and try one small change before drawing a broad conclusion. This keeps the report warm and practical: it gives you language for a possibility while leaving room for context, growth, and surprise.
              </ReportText>
              <ReportLabel>The Takeaway</ReportLabel>
              <ReportText>Use the report as a mirror with a question attached: what would you like to try next?</ReportText>
            </ReportSection>

            {/* Trust the Process (PDF page 26) */}
            <ReportSection
              title="Trust the Process"
              subtitle="See your patterns. Understand your tendencies. Choose your next move."
            >
              <ReportText>{DISCLAIMER}</ReportText>
              <ReportLabel>About Inksight</ReportLabel>
              <ReportText>
                Inksight turns visible handwriting cues into a structured reflection experience. It is designed to support curiosity, not replace professional advice or lived experience.
              </ReportText>
            </ReportSection>

            {/* Your Personal Insight Layer (PDF page 27) */}
            <ReportSection
              title="Your Personal Insight Layer"
              subtitle="Score + interpretation + evidence + action"
            >
              <ReportText>{DISCLAIMER}</ReportText>
            </ReportSection>

            {/* Top 5 Strengths (PDF page 28) */}
            <ReportSection
              title="Top 5 Strengths"
              subtitle="Ranked signals to practice, not labels to perform."
            >
              {dimensions.slice(0, 5).map((d, index) => (
                <ReportText key={d.key || index} className="mb-4 last:mb-0">
                  <b>{index + 1}. {TRAIT_SIGNALS_EXTRA[index] || d.label} · {d.score}/100</b>
                  <br />
                  {d.strength}
                  <br />
                  <span style={{ color: "#9ca3af" }}>
                    Potential blind spot: {d.blind_spot}
                    <br />
                    Cue: {(d.evidence && d.evidence[0]) || "Not enough evidence"}
                  </span>
                </ReportText>
              ))}
            </ReportSection>

            {/* You May Be Someone Who… (PDF page 29) */}
            <ReportSection
              title="You May Be Someone Who…"
              subtitle="Seven readable statements to test against your lived experience."
            >
              {dimensions.map((d) => {
                const phrase = d.essence
                  ? d.essence.charAt(0).toLowerCase() + d.essence.slice(1)
                  : "is still discovering what fits";
                return (
                  <ReportText key={`may-${d.key}`} className="mb-3">
                    • You may be someone who {phrase}.
                  </ReportText>
                );
              })}
              <ReportLabel>A Useful Test</ReportLabel>
              <ReportText>
                Keep the statement that helps you notice a choice. Set aside the statement that does not match your lived experience.
              </ReportText>
            </ReportSection>

            {/* Personalised 30-Day Plan (PDF page 30) */}
            <ReportSection
              title="Personalised 30-Day Plan"
              subtitle="Built from the three lowest-scoring dimensions, with low scores treated as invitations rather than flaws."
            >
              {lowestDimensions.map((d, index) => (
                <ReportText key={`plan-${d.key}`} className="mb-4">
                  <b>Focus {index + 1}: {d.label}</b>
                  <br />
                  {d.next_move}
                  <br />
                  <span style={{ color: "#9ca3af" }}>Why: {d.growth_shift}</span>
                </ReportText>
              ))}
              <ReportLabel>Day 30 Review</ReportLabel>
              <ReportText>
                What became easier? What still needs a smaller experiment? What will you carry into the next month?
              </ReportText>
              <ReportText className="mt-4">
                30-DAY PRINCIPLE: consistent and small is more informative than intense and temporary.
              </ReportText>
            </ReportSection>

            {/* Method + Confidence (PDF page 31) */}
            <ReportSection
              title="Method + Confidence"
              subtitle="What was observed, how it was interpreted, and where the limits are."
            >
              <ReportText>{summary?.method_confidence?.method}</ReportText>
              <ReportText className="mt-4">
                Confidence level: {summary?.method_confidence?.confidence || "unknown"}
              </ReportText>
              <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-6">
                {(summary?.method_confidence?.limitations || []).map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
              <ReportText className="mt-5">{DISCLAIMER}</ReportText>
            </ReportSection>
          </>
        )}

        <p className="text-center text-xs" style={{ color: "#6b7280" }}>
          All entries describe visible image features only. A static image cannot establish physical writing pressure, actual writing speed, or confirmed pen lifts.
        </p>
        <p className="text-center text-xs" style={{ color: "#6b7280" }}>
          INKSIGHT · Reflective handwriting report
        </p>
      </div>
    </div>
  );
};

export default ReportCard;
