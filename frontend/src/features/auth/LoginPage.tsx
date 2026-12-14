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

const schema = z.object({
  username: z.string().trim().min(1, "required"),
  password: z.string().min(1, "required"),
});
type Values = z.infer<typeof schema>;

export function LoginPage() {
  const { t } = useTranslation("auth");
  const errorText = useErrorText();
  const { login } = useSession();
  const [error, setError] = useState<unknown>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  return (
    <AuthLayout title={t("login.title")}>
      <form
        className="space-y-3"
        noValidate
        onSubmit={handleSubmit(async ({ username, password }) => {
          setError(null);
          try {
            await login(username, password);
          } catch (e) {
            setError(e);
          }
        })}
      >
        {error != null && <Alert>{errorText(error)}</Alert>}
        <Field label={t("login.username")} htmlFor="username" error={errors.username?.message}>
          <Input id="username" autoComplete="username" autoFocus {...register("username")} />
        </Field>
        <Field label={t("login.password")} htmlFor="password" error={errors.password?.message}>
          <Input id="password" type="password" autoComplete="current-password" {...register("password")} />
        </Field>
        <Button type="submit" variant="primary" className="w-full" disabled={isSubmitting}>
          {isSubmitting ? t("login.submitting") : t("login.submit")}
        </Button>
      </form>
    </AuthLayout>
  );
}
