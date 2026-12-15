import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { LanguageSwitcher } from "../../components/LanguageSwitcher";
import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Field, Input } from "../../components/ui/Field";
import { PageHeader } from "../../components/ui/States";
import { send } from "../../lib/api";
import { useErrorText } from "../../lib/errors";
import type { User } from "../../lib/types";
import { useSession } from "../auth/session";
import { AppearanceSection } from "./AppearanceSection";

const profileSchema = z.object({ display_name: z.string().trim().max(128, "invalid") });
const passwordSchema = z
  .object({
    current_password: z.string().min(1, "required"),
    new_password: z.string().min(12, "invalid").max(256, "invalid"),
    confirm: z.string(),
  })
  .refine((v) => v.new_password === v.confirm, { path: ["confirm"], message: "mismatch" });

function ProfileForm() {
  const { t } = useTranslation("settings");
  const errorText = useErrorText();
  const { user, setUser } = useSession();
  const form = useForm<z.infer<typeof profileSchema>>({
    resolver: zodResolver(profileSchema),
    defaultValues: { display_name: user?.display_name ?? "" },
  });
  const save = useMutation({
    mutationFn: (v: z.infer<typeof profileSchema>) =>
      send<User>("PATCH", "/auth/me", { display_name: v.display_name || null }),
    onSuccess: setUser,
  });

  return (
    <section className="space-y-3 rounded-lg border border-border bg-surface p-4">
      <h2 className="font-semibold">{t("profile")}</h2>
      {save.error && <Alert>{errorText(save.error)}</Alert>}
      {save.isSuccess && <Alert tone="success">{t("saved")}</Alert>}
      <form className="space-y-3" noValidate onSubmit={form.handleSubmit((v) => save.mutate(v))}>
        <Field label={t("displayName")} htmlFor="s-name" error={form.formState.errors.display_name?.message}>
          <Input id="s-name" {...form.register("display_name")} />
        </Field>
        <Button type="submit" variant="primary" disabled={save.isPending}>
          {t("common:actions.save")}
        </Button>
      </form>
      <div className="border-t border-border pt-3">
        <p className="mb-2 text-sm font-medium">{t("language")}</p>
        <LanguageSwitcher />
        <p className="mt-1 text-xs text-muted">{t("languageHint")}</p>
      </div>
    </section>
  );
}

function PasswordForm() {
  const { t } = useTranslation("settings");
  const errorText = useErrorText();
  const [done, setDone] = useState(false);
  const form = useForm<z.infer<typeof passwordSchema>>({ resolver: zodResolver(passwordSchema) });
  const { errors } = form.formState;
  const change = useMutation({
    mutationFn: (v: z.infer<typeof passwordSchema>) =>
      send("POST", "/auth/password", { current_password: v.current_password, new_password: v.new_password }),
    onSuccess: () => {
      setDone(true);
      form.reset();
    },
    onMutate: () => setDone(false),
  });

  return (
    <section className="space-y-3 rounded-lg border border-border bg-surface p-4">
      <h2 className="font-semibold">{t("password.section")}</h2>
      {change.error && <Alert>{errorText(change.error)}</Alert>}
      {done && <Alert tone="success">{t("password.changed")}</Alert>}
      <form className="space-y-3" noValidate onSubmit={form.handleSubmit((v) => change.mutate(v))}>
        <Field label={t("password.current")} htmlFor="pw-current" error={errors.current_password?.message}>
          <Input id="pw-current" type="password" autoComplete="current-password" {...form.register("current_password")} />
        </Field>
        <Field label={t("password.new")} htmlFor="pw-new" hint={t("password.hint")} error={errors.new_password?.message}>
          <Input id="pw-new" type="password" autoComplete="new-password" {...form.register("new_password")} />
        </Field>
        <Field
          label={t("password.confirm")}
          htmlFor="pw-confirm"
          error={errors.confirm?.message === "mismatch" ? t("password.mismatch") : errors.confirm?.message}
        >
          <Input id="pw-confirm" type="password" autoComplete="new-password" {...form.register("confirm")} />
        </Field>
        <Button type="submit" variant="primary" disabled={change.isPending}>
          {t("password.submit")}
        </Button>
      </form>
    </section>
  );
}

export function SettingsPage() {
  const { t } = useTranslation("settings");
  const { authRequired } = useSession();
  return (
    <section>
      <PageHeader title={t("title")} />
      <div className="grid max-w-2xl gap-4">
        <ProfileForm />
        <AppearanceSection />
        {authRequired && <PasswordForm />}
      </div>
    </section>
  );
}
