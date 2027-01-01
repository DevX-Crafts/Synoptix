type BrandLogoProps = {
  className?: string;
  width?: number;
};

export function BrandLogo({ className, width = 130 }: BrandLogoProps) {
  const basePath = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

  return (
    <span className={`brand-logo-frame ${className ?? ""}`}>
      <img
        src={`${basePath}/diagrams/Synoptix-logo.png`}
        alt="Synoptix"
        width={width}
        height={Math.round(width / 3.233)}
      />
    </span>
  );
}
