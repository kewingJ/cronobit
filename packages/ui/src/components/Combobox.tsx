import { type KeyboardEvent, type ReactNode, useId, useState } from "react";

import { cx } from "../cx";

export interface ComboboxOption {
  id: string;
  label: string;
  /** Secondary text (project name, issue key…). */
  meta?: string;
  leading?: ReactNode;
}

export interface ComboboxProps {
  label: string;
  hideLabel?: boolean;
  placeholder?: string;
  value: ComboboxOption | null;
  options: ComboboxOption[];
  onQueryChange: (query: string) => void;
  onChange: (option: ComboboxOption | null) => void;
  emptyText: string;
  clearText: string;
  loading?: boolean;
  className?: string;
}

/** Search-as-you-type picker following the ARIA combobox pattern (keyboard first). */
export function Combobox({
  label,
  hideLabel,
  placeholder,
  value,
  options,
  onQueryChange,
  onChange,
  emptyText,
  clearText,
  loading,
  className,
}: ComboboxProps) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  // -1: nothing highlighted, so Enter submits the surrounding form with the typed text.
  const [rawActive, setActive] = useState(-1);
  const active = Math.min(rawActive, options.length - 1);

  const choose = (option: ComboboxOption | null) => {
    onChange(option);
    setQuery("");
    setOpen(false);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setOpen(true);
      setActive((index) => Math.min(Math.max(index, -1) + 1, options.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index) => Math.max(index - 1, 0));
    } else if (event.key === "Enter" && open && active >= 0 && options[active]) {
      event.preventDefault();
      choose(options[active]);
    } else if (event.key === "Escape") {
      setOpen(false);
      setActive(-1);
    }
  };

  return (
    <div className={cx("relative flex flex-col gap-1", className)}>
      <label htmlFor={id} className={cx("text-[13px] font-medium", hideLabel && "sr-only")}>
        {label}
      </label>
      <input
        id={id}
        role="combobox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-activedescendant={open && options[active] ? `${id}-${options[active].id}` : undefined}
        placeholder={value ? value.label : placeholder}
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setActive(-1);
          onQueryChange(event.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => window.setTimeout(() => setOpen(false), 120)}
        onKeyDown={onKeyDown}
        className={cx(
          "h-10 rounded-md border border-border-strong bg-surface px-3 text-sm",
          value ? "placeholder:text-text" : "placeholder:text-text-muted",
        )}
      />
      {open && (
        <ul
          id={`${id}-list`}
          role="listbox"
          className="absolute top-full z-10 mt-1 max-h-60 w-full overflow-auto rounded-md border border-border bg-surface py-1 shadow-md"
        >
          {value && (
            <li
              role="option"
              aria-selected={false}
              onMouseDown={() => choose(null)}
              className="cursor-pointer px-3 py-2 text-[13px] text-text-muted hover:bg-surface-2"
            >
              {clearText}
            </li>
          )}
          {options.length === 0 && !loading && (
            <li className="px-3 py-2 text-[13px] text-text-muted">{emptyText}</li>
          )}
          {options.map((option, index) => (
            <li
              key={option.id}
              id={`${id}-${option.id}`}
              role="option"
              aria-selected={value?.id === option.id}
              onMouseDown={() => choose(option)}
              onMouseEnter={() => setActive(index)}
              className={cx(
                "flex cursor-pointer items-center gap-2 px-3 py-2 text-sm",
                index === active && "bg-surface-2",
              )}
            >
              {option.leading}
              <span className="min-w-0 flex-1 truncate">{option.label}</span>
              {option.meta && <span className="text-xs text-text-muted">{option.meta}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
