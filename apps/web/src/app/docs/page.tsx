import Link from "next/link";

import { ArchLogo } from "@/components/arch-logo";

export const metadata = {
  title: "How Shetu works",
  description: "What Shetu does, its rules, how it uses AI, and what it cannot do yet.",
};

const STAGES = [
  [
    "Before leave",
    "An AI interview in Bangla, English or Banglish builds a Role Map: every duty with its evidence. The employee's exact words, a line of the job description, or a suggestion that stays a question until the employee confirms it.",
  ],
  [
    "Cover plan",
    "The AI proposes who covers each duty. The rules below decide whether the plan can be approved. The manager or HR approves, and never the person who prepared the plan.",
  ],
  [
    "During leave",
    "Cover colleagues need no account: each gets a signed link to a phone page listing their own duties, with an Ask the handover box that searches only what the handover says about those duties. Answers cite their sources, or the question is refused and recorded for the manager. From the same page, or signed in, a change is reported in one plain sentence; it takes effect only if the manager approves it.",
  ],
  [
    "At return",
    "The employee sees what changed and which questions went unanswered, and can ask for a lighter start. Nothing becomes permanent without the employee's agreement, and the leave cannot close until everything fits.",
  ],
] as const;

const RULES = [
  [
    "R1",
    "Quote check",
    'A duty marked "said" must quote the interview, and one marked "documented" the job description, word for word; otherwise it becomes a suggestion.',
  ],
  ["R2", "Employee confirmation", "Suggested duties count only after the employee confirms them."],
  ["R3", "Full coverage", "Every confirmed duty has an approved owner for every day of the leave."],
  [
    "R4",
    "Capacity",
    "No one carries more weekly hours than they said they can spare in total, with cover for other leaves counted first.",
  ],
  [
    "R5",
    "Nothing sent during leave",
    "Nothing is assigned to someone who is away, on this leave or on their own.",
  ],
  ["R6", "Every assignment ends", "Temporary assignments end by the return date plus a handback window."],
  ["R7", "Fresh facts", "Availability answers older than 30 days are asked again before they are used."],
  [
    "R8",
    "Return guard",
    "A duty that stays with a colleague, changed or comes back later blocks the leave from closing until the employee agrees. So does a duty with no return decision. The leave closes only once the employee is due back.",
  ],
  [
    "R9",
    "Approval",
    "Only the leave's manager or HR approves, and every approval is written to the audit log.",
  ],
  [
    "R10",
    "Signing authority",
    "A duty that needs a signature goes only to someone allowed to sign that amount.",
  ],
  [
    "R11",
    "Return fit",
    "At return the employee may ask for a lighter start; what comes back on day one must fit.",
  ],
  [
    "R12",
    "Maker and checker",
    "Nobody who prepared a part of a cover plan, or moved the last day, can approve it.",
  ],
] as const;

const RETRIEVAL = [
  ["Same words as the duty", "100%", "100%"],
  ["Question in the employee's own language or script", "100%", "100%"],
  ["Reworded question, no shared keyword", "10%", "70%"],
] as const;

// Measured on 12 Dec 2026 with apps/api/eval (results in eval/results_haiku). One run per method per
// invented employee; five employees with 23 hidden duties in all.
const EVALUATION = [
  ["Job-description checklist (today's practice)", "0 of 23", "0%"],
  ["Fixed form, 8 generic questions", "23 of 23", "8%"],
  ["General chatbot, 6 turns", "about 27% (0 to 75% by employee)", "16%"],
  ["Shetu interview, 12 questions", "23 of 23", "10%"],
] as const;

// Measured on 14 Dec 2026 (results in eval/results_equal and results_equal_hard): both methods get
// 8 questions. One run per method per employee, Claude Haiku in every role, not checked by a person.
const EQUAL = [
  ["Cooperative employee", "23 of 23", "22 of 23"],
  ["Vague first answers", "9 of 23 (39%)", "15 of 23 (65%)"],
] as const;

// Same five employees, but the simulated employee answers vaguely first and gives specifics only when
// asked (eval --hard, results in eval/results_hard). This favours follow-up questions by construction.
const EVALUATION_VAGUE = [
  ["Fixed form, 8 generic questions", "8 of 23 (about 35%)", "33%"],
  ["Shetu interview, 12 questions", "19 of 23 (83%)", "11%"],
] as const;

const LIMITS = [
  "A prototype ready for a pilot, not a production service. All data is synthetic and every screen says so.",
  "Every demo account shares one password. A real deployment signs people in through the organization's identity provider; that is not built yet.",
  "Messages to cover colleagues are shown, not emailed.",
  "Hosting and the main AI models run on free plans with small limits. A local model is supported and has been run, but it is weaker, especially in Bangla.",
  "No real organization has used it yet. Interviews with HR staff and people who returned from leave are planned.",
];

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-12">
      <h2 className="text-xl font-semibold tracking-[-0.01em]">{title}</h2>
      <div className="mt-3 grid gap-3 text-[15px] leading-relaxed text-ink-2">{children}</div>
    </section>
  );
}

/**
 * Public page: what Shetu is, its rules, how AI is used, and what it cannot do yet.
 * AI NOTE: keep every claim true. If a feature changes, change this page in the same push.
 * Plain on purpose.
 */
export default function DocsPage() {
  return (
    <div className="min-h-dvh bg-background">
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-5 py-4">
          <Link href="/sign-in" className="flex items-center gap-2.5">
            <ArchLogo className="h-6 w-auto" />
            <span className="text-lg font-semibold">Shetu</span>
          </Link>
          <Link href="/sign-in" className="text-[13px] font-semibold text-crimson-ink">
            Sign in to the demo
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-3xl px-5 pt-10 pb-20">
        <h1 className="text-[34px] leading-tight font-semibold tracking-[-0.03em] text-balance">
          Shetu keeps a job safe while its owner is on leave
        </h1>
        <p className="mt-4 text-[17px] leading-relaxed text-ink-2">
          It was built for maternity leave and works for any planned leave of two weeks or more. It never asks
          why someone is away: there is no field for the reason. The core idea is that the AI proposes, rules
          written as code check, and people decide.
        </p>

        <Section title="How a leave runs">
          <dl className="grid gap-4">
            {STAGES.map(([name, text]) => (
              <div key={name}>
                <dt className="font-semibold text-foreground">{name}</dt>
                <dd>{text}</dd>
              </div>
            ))}
          </dl>
        </Section>

        <Section title="The rules">
          <p>
            Every rule is a plain function with tests. The model never decides any of them: dates, hours,
            capacity and approvals are computed by code.
          </p>
          <div
            role="region"
            aria-label="Handover rules"
            tabIndex={0}
            className="overflow-x-auto rounded-xl border bg-card focus-visible:outline-2 focus-visible:outline-crimson"
          >
            <table className="w-full min-w-[36rem] text-[13px]">
              <tbody className="divide-y divide-line">
                {RULES.map(([id, name, text]) => (
                  <tr key={id}>
                    <td className="px-4 py-2.5 font-semibold whitespace-nowrap text-foreground">{id}</td>
                    <td className="px-2 py-2.5 font-semibold whitespace-nowrap text-foreground">{name}</td>
                    <td className="px-4 py-2.5 text-ink-2">{text}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>

        <Section title="How AI is used">
          <ul className="grid list-disc gap-2 pl-5">
            <li>
              Two roles, coordinated by code: an interviewer (asks one question at a time, then extracts
              duties) and a planner (proposes cover, parses a reported change, explains the return). Every
              reply is checked against a typed schema before it is used.
            </li>
            <li>
              Every model call goes through one gateway. Groq (Qwen) is tried first, then Gemini, then Claude;
              OpenRouter and a local model running on the organization&rsquo;s own machine are supported too.
            </li>
            <li>
              Ask the handover retrieves passages from that leave&rsquo;s own sources with keyword search and
              answers only from them, citing each one. When nothing fits it refuses and records the question
              for the manager. Before searching, the model writes a line of context for each passage, used to
              find it and never quoted (Contextual Retrieval).
            </li>
            <li>
              Signed-in questions also get facts from a small knowledge graph of who covers each duty, built
              in memory from the leave&rsquo;s records. There is no graph database, and no model builds the
              graph.
            </li>
            <li>The AI never approves anything, and it never scores or ranks a person.</li>
          </ul>
        </Section>

        <Section title="Privacy">
          <ul className="grid list-disc gap-2 pl-5">
            <li>
              Shetu never asks why someone is on leave. There is no field for the reason, and no screen,
              prompt or report asks for or shows one. The employee&rsquo;s free-text answers in the interview
              are kept as typed, so they should describe work, not personal circumstances. Filtering and
              retention rules for free text are something a real deployment must add; this demo uses invented
              data only.
            </li>
            <li>
              What is stored: the duties, the employee&rsquo;s own words about their work, spare hours,
              approvals and an audit log of who did what. Nothing scores or ranks a person.
            </li>
            <li>
              Who sees what: the employee, the manager and HR of the same organization see the leave. A cover
              colleague opens a link that lists their own duties and stops working after the leave; the
              question box on it searches the whole handover for that leave. The person on leave is never
              contacted.
            </li>
            <li>
              Where the AI runs: in this demo, on cloud models (Groq, with Gemini and Claude as fallbacks), so
              interview text is sent to them. All demo data is invented. For real data, an organization can
              run a local model on its own machine so nothing leaves it. We ran one on a laptop; it is weaker,
              especially in Banglish, and we say so rather than hide it.
            </li>
          </ul>
        </Section>

        <Section title="What we have measured">
          <p>
            Retrieval for Ask the handover, on 30 hand-written questions over synthetic duties (10 per kind of
            question, plus 18 questions about things not in the leave, which must be refused). Measured on 10
            Dec 2026. The embeddings column is a test with a local model; the option is built but switched off
            in the live demo, and its threshold was chosen on the same small set. On 14 Dec, adding the
            model-written context to keyword search found reworded questions first 40 to 70% of the time over
            three runs, against 10% without it.
          </p>
          <div
            role="region"
            aria-label="Retrieval results"
            tabIndex={0}
            className="overflow-x-auto rounded-xl border bg-card focus-visible:outline-2 focus-visible:outline-crimson"
          >
            <table className="w-full min-w-[34rem] text-[13px]">
              <thead>
                <tr className="border-b border-line text-left text-muted-foreground">
                  <th className="px-4 py-2.5 font-semibold">Question</th>
                  <th className="px-4 py-2.5 font-semibold">Keyword search alone</th>
                  <th className="px-4 py-2.5 font-semibold">Embeddings (tested)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {RETRIEVAL.map(([kind, bm25, dense]) => (
                  <tr key={kind}>
                    <td className="px-4 py-2.5 text-foreground">{kind}</td>
                    <td className="px-4 py-2.5">{bm25}</td>
                    <td className="px-4 py-2.5">{dense}</td>
                  </tr>
                ))}
                <tr>
                  <td className="px-4 py-2.5 text-foreground">Out-of-scope questions refused</td>
                  <td className="px-4 py-2.5">18 of 18</td>
                  <td className="px-4 py-2.5">18 of 18</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p>
            Interview evaluation, 12 Dec 2026: four ways of finding the work nobody wrote down, on five
            invented employees (Bangla, Banglish and English) whose hidden duties are an answer key, 23 duties
            in all. A simulated employee answered every method, and a judge marked each found duty against the
            key. All roles ran on one model, Claude Haiku 5.5, one run per method per employee.
          </p>
          <div
            role="region"
            aria-label="Interview results with a cooperative employee"
            tabIndex={0}
            className="overflow-x-auto rounded-xl border bg-card focus-visible:outline-2 focus-visible:outline-crimson"
          >
            <table className="w-full min-w-[34rem] text-[13px]">
              <thead>
                <tr className="border-b border-line text-left text-muted-foreground">
                  <th className="px-4 py-2.5 font-semibold">Method</th>
                  <th className="px-4 py-2.5 font-semibold">Hidden duties found</th>
                  <th className="px-4 py-2.5 font-semibold">Found duties not in the key</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {EVALUATION.map(([method, found, extra]) => (
                  <tr key={method}>
                    <td className="px-4 py-2.5 text-foreground">{method}</td>
                    <td className="px-4 py-2.5">{found}</td>
                    <td className="px-4 py-2.5">{extra}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            The same five employees again, but now the simulated employee answers vaguely first, as real
            people often do, and names a hidden duty only when a question asks for specifics (which one, who,
            how large, how often). A form cannot ask a follow-up.
          </p>
          <div
            role="region"
            aria-label="Interview results with a vague first answer"
            tabIndex={0}
            className="overflow-x-auto rounded-xl border bg-card focus-visible:outline-2 focus-visible:outline-crimson"
          >
            <table className="w-full min-w-[34rem] text-[13px]">
              <thead>
                <tr className="border-b border-line text-left text-muted-foreground">
                  <th className="px-4 py-2.5 font-semibold">Method, vague employee</th>
                  <th className="px-4 py-2.5 font-semibold">Hidden duties found</th>
                  <th className="px-4 py-2.5 font-semibold">Found duties not in the key</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {EVALUATION_VAGUE.map(([method, found, extra]) => (
                  <tr key={method}>
                    <td className="px-4 py-2.5 text-foreground">{method}</td>
                    <td className="px-4 py-2.5">{found}</td>
                    <td className="px-4 py-2.5">{extra}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            In the tables above Shetu asks 12 questions and the form only 8. On 14 Dec 2026 we ran both again
            with 8 questions each. With a cooperative employee the form did slightly better. With a vague one
            Shetu kept a lead, smaller than with 12 questions.
          </p>
          <div
            role="region"
            aria-label="Interview results with eight questions for both methods"
            tabIndex={0}
            className="overflow-x-auto rounded-xl border bg-card focus-visible:outline-2 focus-visible:outline-crimson"
          >
            <table className="w-full min-w-[34rem] text-[13px]">
              <thead>
                <tr className="border-b border-line text-left text-muted-foreground">
                  <th className="px-4 py-2.5 font-semibold">Hidden duties found, 8 questions each</th>
                  <th className="px-4 py-2.5 font-semibold">Fixed form</th>
                  <th className="px-4 py-2.5 font-semibold">Shetu interview</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {EQUAL.map(([employee, form, shetu]) => (
                  <tr key={employee}>
                    <td className="px-4 py-2.5 text-foreground">{employee}</td>
                    <td className="px-4 py-2.5">{form}</td>
                    <td className="px-4 py-2.5">{shetu}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="grid list-disc gap-2 pl-5">
            <li>
              With a cooperative employee, a plain fixed form found as many hidden duties as the Shetu
              interview. The form asks about the same areas the interviewer probes, so it is a strong
              baseline, not a naive one. With a vague employee the interview found far more, because it asks a
              follow-up and a form cannot. This second test favours follow-up by construction, so we report it
              separately and never merge it with the first. Beyond questions, Shetu adds the evidence on every
              duty, the twelve rules, the separate approver and the audit trail, which a simulation does not
              measure.
            </li>
            <li>
              The simulated employee is cooperative and the judge is a model from the same family, so these
              numbers compare methods under one simulation. They do not predict how real employees behave. The
              judge&rsquo;s matches were looked over by an AI assistant, not yet by a person.
            </li>
            <li>
              &ldquo;Not in the key&rdquo; does not mean invented. It counts suggestions, which stay questions
              until the employee confirms them, and work the simulated employee mentioned beyond the key.
            </li>
            <li>
              The live app tries Groq first, so these tables measure the method, not the live model. Each cell
              is one run on invented employees.
            </li>
            <li>
              Local models, cooperative employee, Claude as the simulated employee and judge, one run per
              employee: Qwen3 4B found 8 of 23 hidden duties and Gemma 3 4B found 1 of 23, against 23 of 23 on
              the cloud model. A local model keeps all data on the machine, but it is much weaker, especially
              in Banglish.
            </li>
            <li>
              Method, raw runs, every match and the limits: <code>apps/api/eval</code> in the repository.
            </li>
          </ul>
        </Section>

        <Section title="What it cannot do yet">
          <ul className="grid list-disc gap-2 pl-5">
            {LIMITS.map((t) => (
              <li key={t}>{t}</li>
            ))}
          </ul>
        </Section>

        <Section title="After the Congress">
          <ul className="grid list-disc gap-2 pl-5">
            <li>
              First, walk one HR team through Shetu with an invented employee and collect their corrections to
              the rules and the wording.
            </li>
            <li>
              Then a small pilot with one team and one planned leave, with the employee&rsquo;s agreement. The
              pilot team is to be agreed; we do not claim one yet.
            </li>
            <li>
              Before that, sign-in through the organization&rsquo;s own identity provider, cover links sent by
              email, and rules for how long free-text interview answers are kept. The full list is in{" "}
              <a
                className="underline underline-offset-2"
                href="https://github.com/team-anomaly-ai/shetu-congress/blob/main/docs/PATH-TO-PRODUCTION.md"
              >
                the path to a pilot
              </a>
              .
            </li>
          </ul>
        </Section>

        <Section title="Links">
          <ul className="grid list-disc gap-2 pl-5">
            <li>
              <a
                className="underline underline-offset-2"
                href="https://github.com/team-anomaly-ai/shetu-congress"
              >
                Source code and documentation
              </a>
            </li>
            <li>
              <a className="underline underline-offset-2" href="https://youtu.be/XpyHd9gYYn0">
                The three-minute video
              </a>
            </li>
            <li>
              <a className="underline underline-offset-2" href="https://shetu-api.onrender.com/docs">
                The API reference
              </a>
            </li>
          </ul>
        </Section>
      </main>
    </div>
  );
}
