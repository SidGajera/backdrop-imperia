"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Menu, Search, User, X } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { LoginModal } from "@/components/account/login-modal";
import { buttonClasses } from "@/components/ui/button";
import { Container } from "@/components/ui/container";
import { Logo } from "@/components/ui/logo";
import { getCart } from "@/lib/api-client";
import { buildWhatsAppUrl, siteConfig } from "@/lib/site-config";

type NavLink = {
  label: string;
  href: string;
  open_new_tab?: boolean;
};

type HeaderProps = {
  bagCount?: number;
  menuItems?: NavLink[];
};

export function Header({ bagCount: initialBagCount = 0, menuItems }: HeaderProps) {
  const navItems: NavLink[] =
    menuItems && menuItems.length > 0
      ? menuItems
      : siteConfig.navigation.main.map((i) => ({ label: i.label, href: i.href }));
  const router = useRouter();
  const [bagCount, setBagCount] = useState(initialBagCount);
  const [searchOpen, setSearchOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [query, setQuery] = useState("");
  const searchInputRef = useRef<HTMLInputElement>(null);
  const searchPanelId = useId();
  const mobileMenuId = useId();

  const whatsappUrl = buildWhatsAppUrl(
    "Hello Backdrop Imperia, I would like to order a backdrop.",
  );

  useEffect(() => {
    if (searchOpen) {
      searchInputRef.current?.focus();
    }
  }, [searchOpen]);

  useEffect(() => {
    function handleCartUpdated(event: Event) {
      const detail = (event as CustomEvent<{ count?: number }>).detail;
      if (typeof detail?.count === "number") {
        setBagCount(detail.count);
      }
    }
    window.addEventListener("bi-cart-updated", handleCartUpdated);
    getCart()
      .then((data) => {
        if (typeof data.item_count === "number") {
          setBagCount(data.item_count);
        }
      })
      .catch(() => undefined);
    return () => window.removeEventListener("bi-cart-updated", handleCartUpdated);
  }, []);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setSearchOpen(false);
        setMenuOpen(false);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  function handleSearchSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = query.trim();
    setSearchOpen(false);
    setMenuOpen(false);
    if (trimmed) {
      router.push(`/shop?q=${encodeURIComponent(trimmed)}`);
    } else {
      router.push("/shop");
    }
  }

  return (
    <header className="sticky top-0 z-40 border-b border-rule bg-ivory">
      <Container className="flex min-h-[72px] items-center justify-between gap-1.5 px-3 py-3 sm:gap-4 sm:px-6 lg:min-h-[84px]">
        <Link
          href="/"
          className="inline-flex min-h-[44px] min-w-0 shrink items-center overflow-hidden rounded-[2px] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-text"
          aria-label={`${siteConfig.brand.name} home`}
        >
          <Logo tone="light" priority className="h-[16px] w-auto max-w-full sm:h-[26px] xl:h-[30px]" />
        </Link>

        <nav
          aria-label="Primary navigation"
          className="hidden items-center gap-5 lg:flex xl:gap-7"
        >
          {navItems.map((item) => (
            <Link
              key={`${item.href}-${item.label}`}
              href={item.href}
              target={item.open_new_tab ? "_blank" : undefined}
              rel={item.open_new_tab ? "noopener noreferrer" : undefined}
              className="inline-flex min-h-[44px] items-center whitespace-nowrap rounded-[2px] font-body text-[14.5px] font-normal text-ink transition-colors hover:text-gold-text focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-gold-text"
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="flex shrink-0 items-center gap-1 sm:gap-2.5">
          <button
            type="button"
            onClick={() => {
              setMenuOpen(false);
              setSearchOpen((prev) => !prev);
            }}
            aria-expanded={searchOpen}
            aria-controls={searchPanelId}
            aria-label={searchOpen ? "Close search" : "Search backdrops"}
            className="inline-flex h-[44px] w-[44px] items-center justify-center rounded-[2px] border border-transparent text-ink transition-colors hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            {searchOpen ? (
              <X className="h-[19px] w-[19px]" strokeWidth={1.6} aria-hidden="true" />
            ) : (
              <Search className="h-[19px] w-[19px]" strokeWidth={1.6} aria-hidden="true" />
            )}
          </button>

          <div className="hidden lg:block">
            <a
              href={whatsappUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={buttonClasses({
                variant: "outline",
                size: "compact",
                className: "px-4 text-[13.5px] xl:px-5",
              })}
            >
              Order on WhatsApp
            </a>
          </div>

          <button
            type="button"
            onClick={() => {
              const hasSession =
                typeof document !== "undefined" &&
                document.cookie.split(";").some((p) => p.trim().startsWith("bi_cust_csrf="));
              if (hasSession) {
                router.push("/account");
              } else {
                setSearchOpen(false);
                setMenuOpen(false);
                setLoginOpen(true);
              }
            }}
            aria-label="Account"
            className="inline-flex h-[44px] w-[44px] items-center justify-center rounded-[2px] border border-transparent text-ink transition-colors hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
          >
            <User className="h-[19px] w-[19px]" strokeWidth={1.6} aria-hidden="true" />
          </button>

          <Link
            href="/cart"
            className={buttonClasses({
              variant: "primary",
              size: "compact",
              className: "px-2.5 text-[13px] sm:px-5 sm:text-[13.5px]",
            })}
            aria-label={bagCount > 0 ? `Bag, ${bagCount} items` : "Bag"}
          >
            <span>Bag</span>
            {bagCount > 0 ? (
              <span className="inline-flex min-w-[18px] items-center justify-center rounded-[2px] bg-gold px-1 py-0.5 text-[11px] font-semibold leading-none text-ink">
                {bagCount}
              </span>
            ) : null}
          </Link>

          <button
            type="button"
            onClick={() => {
              setSearchOpen(false);
              setMenuOpen((prev) => !prev);
            }}
            aria-expanded={menuOpen}
            aria-controls={mobileMenuId}
            aria-label={menuOpen ? "Close menu" : "Open menu"}
            className="inline-flex h-[44px] w-[44px] items-center justify-center rounded-[2px] border border-rule text-ink transition-colors hover:bg-linen focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text lg:hidden"
          >
            {menuOpen ? (
              <X className="h-[20px] w-[20px]" strokeWidth={1.6} aria-hidden="true" />
            ) : (
              <Menu className="h-[20px] w-[20px]" strokeWidth={1.6} aria-hidden="true" />
            )}
          </button>
        </div>
      </Container>

      {searchOpen ? (
        <div
          id={searchPanelId}
          className="border-t border-rule bg-ivory py-4"
        >
          <Container>
            <form
              onSubmit={handleSearchSubmit}
              role="search"
              aria-label="Search backdrops"
              className="flex flex-col gap-3 sm:flex-row"
            >
              <label htmlFor="header-search-input" className="sr-only">
                Search backdrops
              </label>
              <div className="relative flex-1">
                <Search
                  className="pointer-events-none absolute top-1/2 left-4 h-[18px] w-[18px] -translate-y-1/2 text-muted"
                  strokeWidth={1.6}
                  aria-hidden="true"
                />
                <input
                  ref={searchInputRef}
                  id="header-search-input"
                  type="search"
                  name="q"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Search jungle, castle, boho, maternity..."
                  className="min-h-[52px] w-full rounded-[2px] border border-ink bg-ivory pr-4 pl-11 font-body text-[15px] text-ink placeholder:text-muted/75 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
                />
              </div>
              <button
                type="submit"
                className={buttonClasses({
                  variant: "primary",
                  size: "md",
                  className: "sm:w-auto",
                })}
              >
                Search
              </button>
            </form>
          </Container>
        </div>
      ) : null}

      {menuOpen ? (
        <nav
          id={mobileMenuId}
          aria-label="Mobile navigation"
          className="border-t border-rule bg-ivory lg:hidden"
        >
          <Container className="flex flex-col py-4">
            {navItems.map((item) => (
              <Link
                key={`m-${item.href}-${item.label}`}
                href={item.href}
                onClick={() => setMenuOpen(false)}
                className="flex min-h-[48px] items-center border-b border-rule/70 font-body text-[16px] text-ink transition-colors hover:text-gold-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-gold-text"
              >
                {item.label}
              </Link>
            ))}
            <div className="mt-5 flex flex-col gap-3">
              <a
                href={whatsappUrl}
                target="_blank"
                rel="noopener noreferrer"
                onClick={() => setMenuOpen(false)}
                className={buttonClasses({
                  variant: "outline",
                  size: "md",
                  fullWidth: true,
                })}
              >
                Order on WhatsApp
              </a>
            </div>
          </Container>
        </nav>
      ) : null}
      <LoginModal
        open={loginOpen}
        onClose={() => setLoginOpen(false)}
        onSignedIn={() => router.refresh()}
      />
    </header>
  );
}
