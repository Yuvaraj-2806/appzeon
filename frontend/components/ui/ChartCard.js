import Card from "@/components/ui/Card";

export default function ChartCard({ title, subtitle, children }) {
  return (
    <Card title={title}>
      {subtitle && <p className="text-xs text-slate-500 mb-3">{subtitle}</p>}
      <div className="h-64 w-full">{children}</div>
    </Card>
  );
}
