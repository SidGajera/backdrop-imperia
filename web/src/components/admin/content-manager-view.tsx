"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ArrowDown, ArrowUp, RotateCcw, Trash2 } from "lucide-react";
import { AdminTableSkeleton, useAdmin } from "@/components/admin/admin-shell";
import { Badge } from "@/components/ui/badge";
import { buttonClasses } from "@/components/ui/button";
import { Eyebrow } from "@/components/ui/eyebrow";
import { Input } from "@/components/ui/input";
import { adminFetch, can } from "@/lib/admin-client";
import { API_ROUTES } from "@/lib/api-routes";
import { cn } from "@/lib/cn";

type TabId =
  | "menus"
  | "homepage"
  | "banners"
  | "faqs"
  | "guides"
  | "pages"
  | "trust"
  | "templates"
  | "flags";

const TABS: Array<{ id: TabId; label: string }> = [
  { id: "menus", label: "Menus" },
  { id: "homepage", label: "Homepage" },
  { id: "banners", label: "Banners" },
  { id: "faqs", label: "FAQs" },
  { id: "guides", label: "Guides" },
  { id: "pages", label: "Pages" },
  { id: "trust", label: "Trust stats" },
  { id: "templates", label: "Templates" },
  { id: "flags", label: "Feature flags" },
];

type MenuItemRow = {
  id: number;
  menu_id: number;
  label: string;
  href: string;
  sort_order: number;
  is_visible: boolean;
  status: string;
  deleted_at: string | null;
};
type MenuGroup = { id: number; code: string; title: string; items: MenuItemRow[] };
type SectionRow = {
  id: number;
  section_key: string;
  title: string;
  sort_order: number;
  is_visible: boolean;
  status: string;
  payload_json: Record<string, unknown>;
};
type BannerRow = {
  id: number;
  placement: string;
  title: string;
  body_text: string;
  link_url: string | null;
  status: string;
  deleted_at: string | null;
};
type FaqRow = {
  id: number;
  group_name: string;
  question: string;
  answer: string;
  show_on_home: boolean;
  sort_order: number;
  status: string;
  deleted_at: string | null;
};
type GuideRow = {
  id: number;
  slug: string;
  title: string;
  description: string;
  reading_minutes: number;
  sections_json: Array<{ heading: string; paragraphs: string[] }>;
  status: string;
  deleted_at: string | null;
};
type PageRow = {
  id: number;
  slug: string;
  title: string;
  eyebrow: string | null;
  body_text: string;
  seo_title: string | null;
  seo_description: string | null;
  status: string;
};
type PageVersion = {
  id: number;
  version_number: number;
  title: string;
  created_at: string;
};
type TrustRow = {
  id: number;
  stat_key: string;
  value_text: string;
  label: string;
  icon_name: string;
  last_verified_at: string | null;
  sort_order: number;
  is_visible: boolean;
  status: string;
};
type TemplateRow = {
  id: number;
  template_key: string;
  channel: string;
  body_template: string;
  variables_help: string | null;
  status: string;
};
type FlagRow = {
  id: number;
  flag_key: string;
  label: string;
  description: string;
  is_enabled: boolean;
  status: string;
};

export function ContentManagerView() {
  const { user, toast } = useAdmin();
  const writable = can(user, "cms:write");
  const [tab, setTab] = useState<TabId>("faqs");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [dirty, setDirty] = useState(false);

  const [menus, setMenus] = useState<MenuGroup[]>([]);
  const [sections, setSections] = useState<SectionRow[]>([]);
  const [banners, setBanners] = useState<BannerRow[]>([]);
  const [faqs, setFaqs] = useState<FaqRow[]>([]);
  const [guides, setGuides] = useState<GuideRow[]>([]);
  const [pages, setPages] = useState<PageRow[]>([]);
  const [versionsByPage, setVersionsByPage] = useState<Record<number, PageVersion[]>>({});
  const [trustStats, setTrustStats] = useState<TrustRow[]>([]);
  const [templates, setTemplates] = useState<TemplateRow[]>([]);
  const [flags, setFlags] = useState<FlagRow[]>([]);

  const [newFaq, setNewFaq] = useState({
    group_name: "Delivery",
    question: "",
    answer: "",
    show_on_home: false,
  });
  const [newBanner, setNewBanner] = useState({
    placement: "promo_bar",
    title: "",
    body_text: "",
    link_url: "",
  });
  const [newMenuItem, setNewMenuItem] = useState({ menu_id: 0, label: "", href: "" });

  useEffect(() => {
    function handleBeforeUnload(e: BeforeUnloadEvent) {
      if (dirty) {
        e.preventDefault();
        e.returnValue = "";
      }
    }
    window.addEventListener("beforeunload", handleBeforeUnload);
    return () => window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [dirty]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [m, s, b, f, g, p, t, tp, fl] = await Promise.all([
        adminFetch<MenuGroup[]>(`${API_ROUTES.adminCmsMenus}?include_deleted=true`),
        adminFetch<SectionRow[]>(API_ROUTES.adminCmsHomepageSections),
        adminFetch<BannerRow[]>(`${API_ROUTES.adminCmsBanners}?include_deleted=true`),
        adminFetch<FaqRow[]>(`${API_ROUTES.adminCmsFaqs}?include_deleted=true`),
        adminFetch<GuideRow[]>(API_ROUTES.adminCmsGuides),
        adminFetch<PageRow[]>(API_ROUTES.adminCmsPages),
        adminFetch<TrustRow[]>(API_ROUTES.adminCmsTrustStats),
        adminFetch<TemplateRow[]>(API_ROUTES.adminCmsTemplates),
        adminFetch<FlagRow[]>(API_ROUTES.adminCmsFeatureFlags),
      ]);
      setMenus(m);
      setSections(s);
      setBanners(b);
      setFaqs(f);
      setGuides(g);
      setPages(p);
      setTrustStats(t);
      setTemplates(tp);
      setFlags(fl);
      if (m[0] && newMenuItem.menu_id === 0) {
        setNewMenuItem((prev) => ({ ...prev, menu_id: m[0]?.id ?? 0 }));
      }
      setDirty(false);
    } catch (err) {
      toast(err instanceof Error ? err.message : "Could not load content.", "error");
    } finally {
      setLoading(false);
    }
  }, [toast, newMenuItem.menu_id]);

  useEffect(() => {
    const id = window.setTimeout(() => {
      void loadAll();
    }, 0);
    return () => window.clearTimeout(id);
  }, [loadAll]);

  const q = search.trim().toLowerCase();

  async function saveFaq(e: FormEvent) {
    e.preventDefault();
    if (!newFaq.question.trim() || !newFaq.answer.trim()) {
      toast("Question and answer are required.", "error");
      return;
    }
    try {
      await adminFetch(API_ROUTES.adminCmsFaqs, {
        method: "POST",
        body: JSON.stringify(newFaq),
      });
      setNewFaq({ group_name: "Delivery", question: "", answer: "", show_on_home: false });
      toast("FAQ added.");
      await loadAll();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to save FAQ.", "error");
    }
  }

  async function reorderSections(idx: number, dir: -1 | 1) {
    const next = [...sections];
    const target = idx + dir;
    if (target < 0 || target >= next.length) return;
    const tmp = next[idx]!;
    next[idx] = next[target]!;
    next[target] = tmp;
    setSections(next);
    try {
      await adminFetch(API_ROUTES.adminCmsHomepageReorder, {
        method: "POST",
        body: JSON.stringify({ ordered_ids: next.map((s) => s.id) }),
      });
      toast("Homepage order updated.");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Reorder failed.", "error");
      await loadAll();
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <Eyebrow>Step 30 CMS</Eyebrow>
          <h1 className="mt-1 font-display text-4xl text-ink">Content manager</h1>
        </div>
        <a
          href="/"
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex min-h-[44px] items-center font-body text-sm text-ink underline underline-offset-4 hover:text-gold-text"
        >
          View live storefront
        </a>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-b border-rule pb-3">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={cn(
              "min-h-[40px] rounded-[2px] border px-3.5 font-body text-sm transition-colors",
              tab === t.id
                ? "border-ink bg-ink text-ivory"
                : "border-rule bg-white text-ink hover:bg-linen",
            )}
          >
            {t.label}
          </button>
        ))}
        <div className="ml-auto w-full sm:w-64">
          <Input
            placeholder="Search content..."
            aria-label="Search content"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      {loading ? (
        <AdminTableSkeleton />
      ) : (
        <>
          {tab === "faqs" ? (
            <div className="space-y-6">
              {writable ? (
                <form onSubmit={saveFaq} className="grid grid-cols-1 gap-3 rounded-[2px] border border-rule bg-white p-5 md:grid-cols-2">
                  <Input
                    label="Group"
                    value={newFaq.group_name}
                    onChange={(e) => {
                      setDirty(true);
                      setNewFaq((p) => ({ ...p, group_name: e.target.value }));
                    }}
                  />
                  <Input
                    label="Question"
                    value={newFaq.question}
                    onChange={(e) => {
                      setDirty(true);
                      setNewFaq((p) => ({ ...p, question: e.target.value }));
                    }}
                  />
                  <div className="md:col-span-2">
                    <label htmlFor="faq-new-ans" className="mb-1 block text-sm font-medium text-ink">
                      Answer
                    </label>
                    <textarea
                      id="faq-new-ans"
                      rows={3}
                      value={newFaq.answer}
                      onChange={(e) => {
                        setDirty(true);
                        setNewFaq((p) => ({ ...p, answer: e.target.value }));
                      }}
                      className="w-full rounded-[2px] border border-rule bg-ivory px-3 py-2 text-sm text-ink"
                    />
                  </div>
                  <label className="flex items-center gap-2 text-sm text-ink">
                    <input
                      type="checkbox"
                      checked={newFaq.show_on_home}
                      onChange={(e) => setNewFaq((p) => ({ ...p, show_on_home: e.target.checked }))}
                    />
                    <span>Show on homepage FAQ preview</span>
                  </label>
                  <div className="flex justify-end">
                    <button type="submit" className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
                      Add FAQ
                    </button>
                  </div>
                </form>
              ) : null}

              <div className="divide-y divide-rule rounded-[2px] border border-rule bg-white">
                {faqs
                  .filter(
                    (f) =>
                      !q ||
                      f.question.toLowerCase().includes(q) ||
                      f.group_name.toLowerCase().includes(q),
                  )
                  .map((f) => (
                    <div key={f.id} className="flex flex-wrap items-start justify-between gap-4 p-4">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge variant="ivory">{f.group_name}</Badge>
                          {f.show_on_home ? <Badge variant="gold">Home</Badge> : null}
                          {f.deleted_at ? <Badge variant="ink">Deleted</Badge> : null}
                        </div>
                        <p className="mt-2 font-medium text-ink">{f.question}</p>
                        <p className="mt-1 text-sm text-muted">{f.answer}</p>
                      </div>
                      {writable ? (
                        <div className="flex gap-2">
                          {f.deleted_at ? (
                            <button
                              type="button"
                              aria-label={`Restore ${f.question}`}
                              onClick={async () => {
                                await adminFetch(API_ROUTES.adminCmsFaqRestore(f.id), {
                                  method: "POST",
                                });
                                toast("FAQ restored.");
                                await loadAll();
                              }}
                              className="inline-flex h-[40px] w-[40px] items-center justify-center rounded-[2px] border border-rule text-ink hover:bg-linen"
                            >
                              <RotateCcw className="h-4 w-4" aria-hidden="true" />
                            </button>
                          ) : (
                            <button
                              type="button"
                              aria-label={`Delete ${f.question}`}
                              onClick={async () => {
                                if (!window.confirm("Soft delete this FAQ? You can restore it.")) return;
                                await adminFetch(API_ROUTES.adminCmsFaq(f.id), {
                                  method: "DELETE",
                                });
                                toast("FAQ moved to trash.");
                                await loadAll();
                              }}
                              className="inline-flex h-[40px] w-[40px] items-center justify-center rounded-[2px] border border-rule text-error hover:bg-linen"
                            >
                              <Trash2 className="h-4 w-4" aria-hidden="true" />
                            </button>
                          )}
                        </div>
                      ) : null}
                    </div>
                  ))}
              </div>
            </div>
          ) : null}

          {tab === "menus" ? (
            <div className="space-y-6">
              {writable ? (
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!newMenuItem.label.trim() || !newMenuItem.href.trim()) return;
                    await adminFetch(API_ROUTES.adminCmsMenuItems, {
                      method: "POST",
                      body: JSON.stringify(newMenuItem),
                    });
                    setNewMenuItem((p) => ({ ...p, label: "", href: "" }));
                    toast("Menu link added.");
                    await loadAll();
                  }}
                  className="grid grid-cols-1 gap-3 rounded-[2px] border border-rule bg-white p-4 md:grid-cols-4"
                >
                  <select
                    value={newMenuItem.menu_id}
                    onChange={(e) => setNewMenuItem((p) => ({ ...p, menu_id: Number(e.target.value) }))}
                    className="min-h-[44px] rounded-[2px] border border-rule bg-ivory px-3 text-sm"
                  >
                    {menus.map((m) => (
                      <option key={m.id} value={m.id}>{m.title}</option>
                    ))}
                  </select>
                  <Input
                    placeholder="Label"
                    value={newMenuItem.label}
                    onChange={(e) => setNewMenuItem((p) => ({ ...p, label: e.target.value }))}
                  />
                  <Input
                    placeholder="/path"
                    value={newMenuItem.href}
                    onChange={(e) => setNewMenuItem((p) => ({ ...p, href: e.target.value }))}
                  />
                  <button type="submit" className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
                    Add link
                  </button>
                </form>
              ) : null}

              {menus.map((m) => (
                <section key={m.id} className="rounded-[2px] border border-rule bg-white p-5">
                  <h2 className="font-display text-2xl text-ink">{m.title}</h2>
                  <p className="text-xs text-muted">{m.code}</p>
                  <ul className="mt-4 divide-y divide-rule">
                    {m.items
                      .filter((it) => !q || it.label.toLowerCase().includes(q))
                      .map((it) => (
                        <li key={it.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                          <span>
                            <strong className="text-ink">{it.label}</strong>{" "}
                            <span className="text-muted">({it.href})</span>
                            {it.deleted_at ? <Badge variant="ink" className="ml-2">Deleted</Badge> : null}
                          </span>
                          {writable ? (
                            it.deleted_at ? (
                              <button
                                type="button"
                                onClick={async () => {
                                  await adminFetch(API_ROUTES.adminCmsMenuItemRestore(it.id), { method: "POST" });
                                  await loadAll();
                                }}
                                className="text-xs underline"
                              >
                                Restore
                              </button>
                            ) : (
                              <button
                                type="button"
                                onClick={async () => {
                                  await adminFetch(API_ROUTES.adminCmsMenuItem(it.id), { method: "DELETE" });
                                  await loadAll();
                                }}
                                className="text-xs text-error underline"
                              >
                                Remove
                              </button>
                            )
                          ) : null}
                        </li>
                      ))}
                  </ul>
                </section>
              ))}
            </div>
          ) : null}

          {tab === "homepage" ? (
            <div className="divide-y divide-rule rounded-[2px] border border-rule bg-white">
              {sections.map((s, idx) => (
                <div key={s.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                  <div>
                    <p className="font-medium text-ink">
                      {idx + 1}. {s.title}
                    </p>
                    <p className="text-xs text-muted">{s.section_key}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={s.is_visible ? "ivory" : "ink"}>
                      {s.is_visible ? "Visible" : "Hidden"}
                    </Badge>
                    {writable ? (
                      <>
                        <button
                          type="button"
                          onClick={async () => {
                            await adminFetch(API_ROUTES.adminCmsHomepageSection(s.id), {
                              method: "PATCH",
                              body: JSON.stringify({
                                title: s.title,
                                sort_order: s.sort_order,
                                is_visible: !s.is_visible,
                                status: s.status,
                              }),
                            });
                            toast(`${s.title} ${s.is_visible ? "hidden" : "shown"}.`);
                            await loadAll();
                          }}
                          className="min-h-[38px] rounded-[2px] border border-rule px-3 text-xs text-ink hover:bg-linen"
                        >
                          {s.is_visible ? "Hide" : "Show"}
                        </button>
                        <button
                          type="button"
                          aria-label={`Move ${s.title} up`}
                          disabled={idx === 0}
                          onClick={() => reorderSections(idx, -1)}
                          className="inline-flex h-[38px] w-[38px] items-center justify-center rounded-[2px] border border-rule disabled:opacity-40"
                        >
                          <ArrowUp className="h-4 w-4" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          aria-label={`Move ${s.title} down`}
                          disabled={idx === sections.length - 1}
                          onClick={() => reorderSections(idx, 1)}
                          className="inline-flex h-[38px] w-[38px] items-center justify-center rounded-[2px] border border-rule disabled:opacity-40"
                        >
                          <ArrowDown className="h-4 w-4" aria-hidden="true" />
                        </button>
                      </>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          ) : null}

          {tab === "banners" ? (
            <div className="space-y-6">
              {writable ? (
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    if (!newBanner.title.trim()) return;
                    await adminFetch(API_ROUTES.adminCmsBanners, {
                      method: "POST",
                      body: JSON.stringify({
                        ...newBanner,
                        link_url: newBanner.link_url || null,
                      }),
                    });
                    setNewBanner({ placement: "promo_bar", title: "", body_text: "", link_url: "" });
                    toast("Banner created.");
                    await loadAll();
                  }}
                  className="grid grid-cols-1 gap-3 rounded-[2px] border border-rule bg-white p-4 md:grid-cols-4"
                >
                  <select
                    value={newBanner.placement}
                    onChange={(e) => setNewBanner((p) => ({ ...p, placement: e.target.value }))}
                    className="min-h-[44px] rounded-[2px] border border-rule bg-ivory px-3 text-sm"
                  >
                    <option value="promo_bar">Promo bar</option>
                    <option value="popup">Welcome popup</option>
                    <option value="home">Home banner</option>
                  </select>
                  <Input
                    placeholder="Title"
                    value={newBanner.title}
                    onChange={(e) => setNewBanner((p) => ({ ...p, title: e.target.value }))}
                  />
                  <Input
                    placeholder="Banner copy"
                    value={newBanner.body_text}
                    onChange={(e) => setNewBanner((p) => ({ ...p, body_text: e.target.value }))}
                  />
                  <button type="submit" className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[44px]" })}>
                    Add banner
                  </button>
                </form>
              ) : null}
              <div className="divide-y divide-rule rounded-[2px] border border-rule bg-white">
                {banners.map((b) => (
                  <div key={b.id} className="flex items-center justify-between gap-4 p-4">
                    <div>
                      <Badge variant="gold">{b.placement}</Badge>
                      <p className="mt-1 font-medium text-ink">{b.title}</p>
                      <p className="text-sm text-muted">{b.body_text}</p>
                    </div>
                    {writable && !b.deleted_at ? (
                      <button
                        type="button"
                        onClick={async () => {
                          await adminFetch(API_ROUTES.adminCmsBanner(b.id), { method: "DELETE" });
                          toast("Banner deleted.");
                          await loadAll();
                        }}
                        className="text-xs text-error underline"
                      >
                        Delete
                      </button>
                    ) : null}
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          {tab === "guides" ? (
            <div className="divide-y divide-rule rounded-[2px] border border-rule bg-white">
              {guides.map((g) => (
                <div key={g.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                  <div>
                    <p className="font-medium text-ink">{g.title}</p>
                    <p className="text-sm text-muted">{g.description}</p>
                    <p className="mt-1 text-xs text-muted">
                      /guides/{g.slug} &middot; {g.reading_minutes} min read
                    </p>
                  </div>
                  <a
                    href={`/guides/${g.slug}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-sm underline"
                  >
                    View
                  </a>
                </div>
              ))}
            </div>
          ) : null}

          {tab === "pages" ? (
            <div className="space-y-4">
              {pages.map((p) => (
                <section key={p.id} className="rounded-[2px] border border-rule bg-white p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h2 className="font-display text-2xl text-ink">{p.title}</h2>
                      <p className="text-xs text-muted">/{p.slug}</p>
                    </div>
                    <div className="flex gap-3">
                      <button
                        type="button"
                        onClick={async () => {
                          const vs = await adminFetch<PageVersion[]>(
                            API_ROUTES.adminCmsPageVersions(p.id),
                          );
                          setVersionsByPage((prev) => ({ ...prev, [p.id]: vs }));
                        }}
                        className="text-sm underline"
                      >
                        History
                      </button>
                      <a
                        href={`/${p.slug}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-sm underline"
                      >
                        View on site
                      </a>
                    </div>
                  </div>
                  <p className="mt-2 text-sm text-muted">{p.body_text}</p>
                  {versionsByPage[p.id] ? (
                    <ul className="mt-3 space-y-1 border-t border-rule pt-3 text-xs text-muted">
                      {versionsByPage[p.id]!.map((v) => (
                        <li key={v.id} className="flex items-center justify-between gap-2">
                          <span>
                            v{v.version_number}: {v.title}
                          </span>
                          {writable ? (
                            <button
                              type="button"
                              onClick={async () => {
                                await adminFetch(
                                  API_ROUTES.adminCmsPageRestoreVersion(p.id, v.id),
                                  { method: "POST" },
                                );
                                toast(`Restored v${v.version_number}.`);
                                await loadAll();
                              }}
                              className="underline"
                            >
                              Restore
                            </button>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </section>
              ))}
            </div>
          ) : null}

          {tab === "trust" ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              {trustStats.map((st) => (
                <div key={st.id} className="space-y-3 rounded-[2px] border border-rule bg-white p-5">
                  <p className="text-xs uppercase text-muted">{st.stat_key}</p>
                  <Input
                    label="Value"
                    disabled={!writable}
                    value={st.value_text}
                    onChange={(e) => {
                      setDirty(true);
                      setTrustStats((prev) =>
                        prev.map((x) => (x.id === st.id ? { ...x, value_text: e.target.value } : x)),
                      );
                    }}
                  />
                  <Input
                    label="Label"
                    disabled={!writable}
                    value={st.label}
                    onChange={(e) => {
                      setDirty(true);
                      setTrustStats((prev) =>
                        prev.map((x) => (x.id === st.id ? { ...x, label: e.target.value } : x)),
                      );
                    }}
                  />
                  {writable ? (
                    <button
                      type="button"
                      onClick={async () => {
                        await adminFetch(API_ROUTES.adminCmsTrustStat(st.id), {
                          method: "PATCH",
                          body: JSON.stringify(st),
                        });
                        toast("Trust stat updated.");
                        await loadAll();
                      }}
                      className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[40px]" })}
                    >
                      Save
                    </button>
                  ) : null}
                </div>
              ))}
            </div>
          ) : null}

          {tab === "templates" ? (
            <div className="space-y-4">
              {templates.map((tp) => (
                <div key={tp.id} className="space-y-2 rounded-[2px] border border-rule bg-white p-5">
                  <div className="flex items-center justify-between gap-2">
                    <p className="font-medium text-ink">{tp.template_key}</p>
                    <Badge variant="ivory">{tp.channel}</Badge>
                  </div>
                  <textarea
                    rows={2}
                    disabled={!writable}
                    value={tp.body_template}
                    onChange={(e) => {
                      setDirty(true);
                      setTemplates((prev) =>
                        prev.map((x) => (x.id === tp.id ? { ...x, body_template: e.target.value } : x)),
                      );
                    }}
                    className="w-full rounded-[2px] border border-rule bg-ivory px-3 py-2 text-sm text-ink"
                  />
                  {tp.variables_help ? (
                    <p className="text-xs text-muted">Variables: {tp.variables_help}</p>
                  ) : null}
                  {writable ? (
                    <button
                      type="button"
                      onClick={async () => {
                        await adminFetch(API_ROUTES.adminCmsTemplate(tp.id), {
                          method: "PATCH",
                          body: JSON.stringify(tp),
                        });
                        toast("Template saved.");
                        await loadAll();
                      }}
                      className={buttonClasses({ variant: "primary", size: "compact", className: "min-h-[40px]" })}
                    >
                      Save template
                    </button>
                  ) : null}
                </div>
              ))}
            </div>
          ) : null}

          {tab === "flags" ? (
            <div className="divide-y divide-rule rounded-[2px] border border-rule bg-white">
              {flags.map((fl) => (
                <div key={fl.id} className="flex items-center justify-between gap-4 p-4">
                  <div>
                    <p className="font-medium text-ink">{fl.label}</p>
                    <p className="text-sm text-muted">{fl.description}</p>
                    <p className="text-xs text-muted">{fl.flag_key}</p>
                  </div>
                  {writable ? (
                    <button
                      type="button"
                      onClick={async () => {
                        await adminFetch(API_ROUTES.adminCmsFeatureFlag(fl.id), {
                          method: "PATCH",
                          body: JSON.stringify({ ...fl, is_enabled: !fl.is_enabled }),
                        });
                        toast(`${fl.label} turned ${fl.is_enabled ? "OFF" : "ON"}.`);
                        await loadAll();
                      }}
                      className={buttonClasses({
                        variant: fl.is_enabled ? "primary" : "outline",
                        size: "compact",
                        className: "min-h-[40px]",
                      })}
                    >
                      {fl.is_enabled ? "ON" : "OFF"}
                    </button>
                  ) : (
                    <Badge variant="ivory">{fl.is_enabled ? "ON" : "OFF"}</Badge>
                  )}
                </div>
              ))}
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
