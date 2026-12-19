import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from 'react';
import { Search } from 'lucide-react';

interface FormFieldProps {
  label: string;
  htmlFor: string;
  helperText?: string;
  error?: string;
  required?: boolean;
  className?: string;
  children: ReactNode;
}

export function FormField({
  label,
  htmlFor,
  helperText,
  error,
  required,
  className = '',
  children,
}: FormFieldProps) {
  return (
    <div className={className}>
      <label
        htmlFor={htmlFor}
        className="mb-1.5 block text-xs font-medium text-slate-700"
      >
        {label}
        {required && <span className="ml-0.5 text-rose-600">*</span>}
      </label>
      {children}
      {error ? (
        <p className="mt-1 text-[11px] font-medium text-rose-600" role="alert">
          {error}
        </p>
      ) : helperText ? (
        <p className="mt-1 text-[11px] text-slate-500">{helperText}</p>
      ) : null}
    </div>
  );
}

const CONTROL_BASE =
  'w-full rounded-xl border bg-white px-3.5 text-[13px] text-navy-950 placeholder:text-slate-400 transition-colors focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/15 disabled:cursor-not-allowed disabled:bg-surface-muted disabled:text-slate-500';

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  hasError?: boolean;
}

export function Input({ hasError = false, className = '', ...rest }: InputProps) {
  return (
    <input
      className={`${CONTROL_BASE} min-h-[40px] py-2 ${
        hasError ? 'border-rose-400 focus:border-rose-500 focus:ring-rose-500/15' : 'border-line-strong'
      } ${className}`}
      {...rest}
    />
  );
}

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  hasError?: boolean;
}

export function Select({ hasError = false, className = '', children, ...rest }: SelectProps) {
  return (
    <select
      className={`${CONTROL_BASE} min-h-[40px] py-2 pr-8 ${
        hasError ? 'border-rose-400 focus:border-rose-500 focus:ring-rose-500/15' : 'border-line-strong'
      } ${className}`}
      {...rest}
    >
      {children}
    </select>
  );
}

interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  hasError?: boolean;
}

export function Textarea({ hasError = false, className = '', ...rest }: TextareaProps) {
  return (
    <textarea
      className={`${CONTROL_BASE} min-h-[88px] py-2.5 leading-relaxed ${
        hasError ? 'border-rose-400 focus:border-rose-500 focus:ring-rose-500/15' : 'border-line-strong'
      } ${className}`}
      {...rest}
    />
  );
}

interface SearchInputProps extends InputHTMLAttributes<HTMLInputElement> {
  containerClassName?: string;
}

export function SearchInput({ containerClassName = '', className = '', ...rest }: SearchInputProps) {
  return (
    <div className={`relative ${containerClassName}`}>
      <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
      <input
        type="search"
        className={`${CONTROL_BASE} min-h-[36px] rounded-full border-line bg-surface-subtle py-1.5 pl-9 pr-3.5 text-xs focus:bg-white ${className}`}
        {...rest}
      />
    </div>
  );
}

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: ReactNode;
  description?: ReactNode;
}

export function Checkbox({ label, description, id, className = '', ...rest }: CheckboxProps) {
  return (
    <label
      htmlFor={id}
      className={`flex cursor-pointer items-start gap-2.5 text-xs text-slate-700 ${className}`}
    >
      <input
        id={id}
        type="checkbox"
        className="mt-0.5 h-4 w-4 shrink-0 rounded border-line-strong text-teal-600 accent-teal-600 focus:ring-teal-600"
        {...rest}
      />
      <span className="min-w-0 leading-relaxed">
        <span className="font-medium text-navy-950">{label}</span>
        {description && <span className="mt-0.5 block text-[11px] text-slate-500">{description}</span>}
      </span>
    </label>
  );
}
