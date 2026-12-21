"use client";

import {
  ArrowLeftRight,
  ClipboardList,
  FileText,
  FolderOpen,
  Image as ImageIcon,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Package,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Star,
  Ticket,
  UserCog,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import { Icon, type IconName } from "@/components/ui/icon";
import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { AdminApiError, adminFetch, can, type AdminUser } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { cn } from "@/lib/cn";
import { ROUTES } from "@/lib/routes";

type ToastItem = { id: number; message: string; tone: "success" | "error" };

type AdminContextValue = {
  user: AdminUser | null;
  loading: boolean;
  toast: (message: string, tone?: "success" | "error") => void;
  refreshUser: () => Promise<void>;
};

const AdminContext = createContext<AdminContextValue>({
  user: null,
  loading: true,
  toast: () => {},
  refreshUser: async () => {},
});

export function useAdmin() {
  return useContext(AdminContext);
}

export function useUnsavedChangesWarning(dirty: boolean) {
  useEffect(() => {
    if (!dirty) return;
    const handler = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirty]);
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  danger = true,
  busy = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  message: string;
  confirmLabel?: string;
  danger?: boolean;
  busy?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <div className="w-full max-w-md rounded-xl border border-rule bg-ivory p-6 shadow-xl">
        <h2 id="confirm-dialog-title" className="font-display text-2xl text-ink">
          {title}
        </h2>
        <p className="mt-2 text-sm text-muted">{message}</p>
        <div className="mt-6 flex justify-end gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={onCancel}
            className="min-h-[44px] rounded-[2px] border border-rule bg-white px-4 text-sm font-medium text-ink hover:bg-ivory"
          >
            Cancel
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onConfirm}
            className={cn(
              "min-h-[44px] rounded-[2px] px-4 text-sm font-medium text-ivory disabled:opacity-50",
              danger ? "bg-error hover:opacity-90" : "bg-ink hover:bg-ink-hover",
            )}
          >
            {busy ? "Working..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export function AdminTableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div className="space-y-3 rounded-[2px] border border-rule bg-white p-5">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-10 animate-pulse rounded bg-linen/70" />
      ))}
    </div>
  );
}

export function AdminEmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: IconName;
}) {
  return (
    <div className="rounded-[2px] border border-dashed border-rule bg-white px-6 py-12 text-center">
      {icon ? <Icon name={icon} size={48} className="mx-auto mb-3 text-ink" /> : null}
      <p className="font-display text-2xl text-ink">{title}</p>
      <p className="mt-2 text-sm text-muted">{description}</p>
      {action ? <div className="mt-5 flex justify-center">{action}</div> : null}
    </div>
  );
}

const NAV_ITEMS = [
  { href: ROUTES.admin, label: "Dashboard", icon: LayoutDashboard, perm: "dashboard:read" },
  { href: ROUTES.adminFunnel, label: "Funnel", icon: ClipboardList, perm: "dashboard:read" },
  { href: ROUTES.adminProducts, label: "Products", icon: Package, perm: "products:read" },
  { href: ROUTES.adminMedia, label: "Media library", icon: ImageIcon, perm: "media:read" },
  {
    href: ROUTES.adminCollections,
    label: "Collections",
    icon: FolderOpen,
    perm: "collections:read",
  },
  { href: ROUTES.adminOrders, label: "Orders", icon: ClipboardList, perm: "orders:read" },
  { href: ROUTES.adminEnquiries, label: "Enquiries", icon: MessageSquare, perm: "enquiries:read" },
  { href: ROUTES.adminReviews, label: "Reviews", icon: Star, perm: "reviews:read" },
  { href: ROUTES.adminRedirects, label: "Redirects", icon: ArrowLeftRight, perm: "redirects:read" },
  { href: ROUTES.adminCoupons, label: "Coupons", icon: Ticket, perm: "coupons:read" },
  { href: ROUTES.adminCustomers, label: "Customers", icon: Users, perm: "customers:read" },
  { href: ROUTES.adminContent, label: "Content (CMS)", icon: FileText, perm: "cms:read" },
  { href: ROUTES.adminHeroSlides, label: "Hero slider", icon: SlidersHorizontal, perm: "cms:read" },
  { href: ROUTES.adminSettings, label: "Settings & policies", icon: Settings, perm: "settings:read" },
  { href: ROUTES.adminUsers, label: "Admin users", icon: UserCog, perm: "users:read" },
  { href: ROUTES.adminAuditLog, label: "Audit log", icon: ShieldCheck, perm: "audit:read" },
  { href: ROUTES.adminSessions, label: "Security", icon: ShieldCheck, perm: "dashboard:read" },
] as const;

export function AdminShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isLoginRoute = pathname === ROUTES.adminLogin;

  const [user, setUser] = useState<AdminUser | null>(null);
  const [loading, setLoading] = useState(!isLoginRoute);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const toast = useCallback((message: string, tone: "success" | "error" = "success") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, message, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4200);
  }, []);

  const refreshUser = useCallback(async () => {
    if (isLoginRoute) return;
    setLoading(true);
    try {
      const me = await adminFetch<AdminUser>(API_ROUTES.adminMe);
      setUser(me);
    } catch (err) {
      if (err instanceof AdminApiError && err.status === 401) {
        router.replace(ROUTES.adminLogin);
        return;
      }
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, [isLoginRoute, router]);

  useEffect(() => {
    let active = true;
    if (isLoginRoute) return () => { active = false; };
    void (async () => {
      try {
        const me = await adminFetch<AdminUser>(API_ROUTES.adminMe);
        if (active) setUser(me);
      } catch (err) {
        if (!active) return;
        if (err instanceof AdminApiError && err.status === 401) {
          router.replace(ROUTES.adminLogin);
          return;
        }
        setUser(null);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [isLoginRoute, router]);

  const handleLogout = async () => {
    try {
      await adminFetch(API_ROUTES.adminLogout, { method: "POST" });
    } catch {
      // clear locally anyway
    }
    setUser(null);
    router.push(ROUTES.adminLogin);
  };

  if (isLoginRoute) {
    return (
      <AdminContext.Provider value={{ user, loading: false, toast, refreshUser }}>
        <div className="min-h-[60vh] bg-ivory py-12">{children}</div>
        <ToastStack toasts={toasts} />
      </AdminContext.Provider>
    );
  }

  const visibleNav = NAV_ITEMS.filter((item) => can(user, item.perm));

  const sidebarContent = (
    <div className="flex h-full flex-col bg-ink text-ivory">
      <div className="flex items-center justify-between border-b border-dark-rule px-5 py-4">
        <div>
          <p className="font-display text-2xl leading-none text-ivory">Backdrop Imperia</p>
          <p className="mt-1 text-xs uppercase tracking-[0.16em] text-ivory/70">Admin panel</p>
        </div>
        <button
          type="button"
          onClick={() => setDrawerOpen(false)}
          className="inline-flex h-11 w-11 items-center justify-center rounded-[2px] text-ivory lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>
      <nav aria-label="Admin navigation" className="flex-1 overflow-y-auto px-3 py-4">
        <ul className="space-y-1">
          {visibleNav.map((item) => {
            const active =
              item.href === ROUTES.admin
                ? pathname === ROUTES.admin
                : pathname.startsWith(item.href);
            const Icon = item.icon;
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  onClick={() => setDrawerOpen(false)}
                  className={cn(
                    "flex min-h-[44px] items-center gap-3 rounded-[2px] px-3 text-sm font-medium transition-colors",
                    active
                      ? "bg-ivory text-ink"
                      : "text-ivory/85 hover:bg-ink-hover hover:text-ivory",
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <div className="border-t border-dark-rule p-4">
        {user ? (
          <div className="mb-3">
            <p className="truncate text-sm font-medium text-ivory">{user.full_name}</p>
            <p className="truncate text-xs text-ivory/70">
              {user.email} ({user.role})
            </p>
          </div>
        ) : null}
        <button
          type="button"
          onClick={handleLogout}
          className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-[2px] border border-dark-rule px-3 text-sm font-medium text-ivory hover:bg-ink-hover"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </div>
    </div>
  );

  return (
    <AdminContext.Provider value={{ user, loading, toast, refreshUser }}>
      <div className="flex min-h-screen bg-ivory text-ink">
        <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

        {drawerOpen ? (
          <div className="fixed inset-0 z-50 flex lg:hidden">
            <div className="w-72 max-w-[85vw]">{sidebarContent}</div>
            <button
              type="button"
              aria-label="Close overlay"
              className="flex-1 bg-black/40"
              onClick={() => setDrawerOpen(false)}
            />
          </div>
        ) : null}

        <div className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-16 items-center justify-between border-b border-rule bg-white px-4 lg:px-8">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setDrawerOpen(true)}
                className="inline-flex h-11 w-11 items-center justify-center rounded-[2px] border border-rule text-ink lg:hidden"
                aria-label="Open menu"
              >
                <Menu className="h-5 w-5" />
              </button>
              <Link
                href={ROUTES.home}
                className="text-sm font-medium text-ink underline-offset-4 hover:underline"
              >
                View storefront
              </Link>
            </div>
            {user ? (
              <span className="rounded-[2px] border border-rule bg-linen px-3 py-1 text-xs font-medium uppercase tracking-wider text-ink">
                {user.role}
              </span>
            ) : null}
          </header>

          <main className="flex-1 p-4 lg:p-8">
            {loading ? <AdminTableSkeleton rows={8} /> : children}
          </main>
        </div>
      </div>
      <ToastStack toasts={toasts} />
    </AdminContext.Provider>
  );
}

function ToastStack({ toasts }: { toasts: ToastItem[] }) {
  if (toasts.length === 0) return null;
  return (
    <div
      className="fixed bottom-4 right-4 z-[60] flex max-w-sm flex-col gap-2"
      role="status"
      aria-live="polite"
    >
      {toasts.map((t) => (
        <div
          key={t.id}
          className={cn(
            "rounded-[2px] border px-4 py-3 text-sm font-medium shadow-lg",
            t.tone === "success"
              ? "border-dark-rule bg-ink text-ivory"
              : "border-error/40 bg-error text-white",
          )}
        >
          {t.message}
        </div>
      ))}
    </div>
  );
}
