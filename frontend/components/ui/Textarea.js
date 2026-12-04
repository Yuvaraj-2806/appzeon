import { forwardRef, useId } from "react";

const Textarea = forwardRef(function Textarea(
  { label, error, id, rows = 3, className = "", ...props },
  ref
) {
  const generatedId = useId();
  const areaId = id || generatedId;

  return (
    <div className="w-full">
      {label && (
        <label
          htmlFor={areaId}
          className="block text-sm font-medium text-slate-700 mb-1"
        >
          {label}
        </label>
      )}
      <textarea
        ref={ref}
        id={areaId}
        rows={rows}
        className={`w-full rounded-lg border bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-indigo-500 ${
          error ? "border-red-400" : "border-slate-300"
        } ${className}`}
        {...props}
      />
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
});

export default Textarea;
