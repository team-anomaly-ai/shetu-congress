import {
  BookOpen,
  BriefcaseBusiness,
  Calculator,
  ChartColumn,
  Files,
  Landmark,
  Package,
  ReceiptText,
  ShieldCheck,
  Users,
  Wallet,
} from "lucide-react";

// A color and a symbol for the type of work, independent of access level and approval status.
export function jobCategory(title: string) {
  if (/procurement|purchas/i.test(title)) return { icon: Package, tone: "violet" };
  if (/compliance|audit/i.test(title)) return { icon: ShieldCheck, tone: "blue" };
  if (/grants/i.test(title)) return { icon: /account/i.test(title) ? BookOpen : Files, tone: "blue" };
  if (/budget|analyst/i.test(title)) return { icon: ChartColumn, tone: "teal" };
  if (/account/i.test(title))
    return {
      icon: /junior/i.test(title) ? ReceiptText : /officer/i.test(title) ? BookOpen : Calculator,
      tone: "copper",
    };
  if (/finance/i.test(title)) return { icon: /officer/i.test(title) ? Wallet : Landmark, tone: "teal" };
  if (/human resources|\bHR\b|people/i.test(title)) return { icon: Users, tone: "rose" };
  return { icon: BriefcaseBusiness, tone: "neutral" };
}
export function JobTitle({ title }: { title: string }) {
  const { icon: Icon, tone } = jobCategory(title);
  return (
    <span data-job={tone} className="job-title">
      <Icon className="mt-0.5 size-3.5 shrink-0" aria-hidden />
      {title}
    </span>
  );
}
