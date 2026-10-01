type IconProps = {
  className?: string;
};

export function InputIcon({ className }: IconProps) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M8 3v3M16 3v3M4 8h16" strokeLinecap="round" />
      <rect x="3.5" y="4.5" width="17" height="16" rx="3" />
      <path d="M8 13h3M8 16.5h6" strokeLinecap="round" />
      <path d="M14.5 12.5l1.3 1.3 2.7-2.9" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function SearchLawIcon({ className }: IconProps) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M12 3v15" strokeLinecap="round" />
      <path d="M4 7h16" strokeLinecap="round" />
      <path d="M4 7l-2.4 5a2.4 2.4 0 0 0 4.8 0L4 7Z" strokeLinejoin="round" />
      <path d="M20 7l-2.4 5a2.4 2.4 0 0 0 4.8 0L20 7Z" strokeLinejoin="round" />
      <path d="M8 21h8" strokeLinecap="round" />
    </svg>
  );
}

export function VerifyIcon2({ className }: IconProps) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M12 3l7 3v5.2c0 4.3-2.9 7.7-7 9.3-4.1-1.6-7-5-7-9.3V6l7-3Z" strokeLinejoin="round" />
      <path d="M8.8 12.2l2.2 2.2 4.2-4.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function CheckBadgeIcon({ className }: IconProps) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
      <circle cx="12" cy="12" r="8.5" />
      <path d="M8.5 12.3l2.3 2.3 4.7-5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function DocMatchIcon({ className }: IconProps) {
  return (
    <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M6 3.5h8l4 4V20a0.5 0.5 0 0 1-.5.5H6a0.5 0.5 0 0 1-.5-.5V4a0.5 0.5 0 0 1 .5-.5Z" strokeLinejoin="round" />
      <path d="M14 3.5V8h4" strokeLinejoin="round" />
      <path d="M8 12h4M8 15.3h6" strokeLinecap="round" />
    </svg>
  );
}
