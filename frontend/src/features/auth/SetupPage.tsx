import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { Alert } from "../../components/ui/Alert";
import { Button } from "../../components/ui/Button";
import { Field, Input } from "../../components/ui/Field";
import { useErrorText } from "../../lib/errors";
import { AuthLayout } from "./AuthLayout";
import { useSession } from "./session";

const schema = z
  .object({
    username: z
      .string()
      .trim()
      .toLowerCase()
      .min(3, "invalid")
      .max(64, "invalid")
      .regex(/^[a-z0-9._-]+$/, "invalid"),
    displayName: z.string().trim().max(128),
    password: z.string().min(12, "invalid").max(256, "invalid"),
    confirm: z.string(),
  })
  .refine((v) => v.password === v.confirm, { path: ["confirm"], message: "mismatch" });
type Values = z.infer<typeof schema>;

export function SetupPage() {
  const { t } = useTranslation("auth");
  const errorText = useErrorText();
  const { setup } = useSession();
  const [error, setError] = useState<unknown>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  return (
    <AuthLayout title={t("setup.title")}>
      <p className="mb-3 text-sm text-muted">{t("setup.intro")}</p>
      <form
        className="space-y-3"
        noValidate
        onSubmit={handleSubmit(async (v) => {
          setError(null);
          try {
            await setup({ username: v.username, password: v.password, displayName: v.displayName });
          } catch (e) {
            setError(e);
          }
        })}
      >
        {error != null && <Alert>{errorText(error)}</Alert>}
        <Field label={t("login.username")} htmlFor="username" error={errors.username?.message}>
          <Input id="username" autoComplete="username" autoFocus {...register("username")} />
        </Field>
        <Field label={t("setup.displayName")} htmlFor="displayName" error={errors.displayName?.message}>
          <Input id="displayName" {...register("displayName")} />
        </Field>
        <Field
          label={t("login.password")}
          htmlFor="password"
          hint={t("setup.passwordHint")}
          error={errors.password?.message}
        >
          <Input id="password" type="password" autoComplete="new-password" {...register("password")} />
        </Field>
        <Field
          label={t("setup.confirmPassword")}
          htmlFor="confirm"
          error={errors.confirm?.message === "mismatch" ? t("setup.mismatch") : errors.confirm?.message}
        >
          <Input id="confirm" type="password" autoComplete="new-password" {...register("confirm")} />
        </Field>
        <Button type="submit" variant="primary" className="w-full" disabled={isSubmitting}>
          {t("setup.submit")}
        </Button>
      </form>
    </AuthLayout>
  );
}
