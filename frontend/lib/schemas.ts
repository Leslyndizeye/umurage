import { z } from "zod";

export const loginSchema = z.object({
  email: z
    .string()
    .trim()
    .min(3, "Enter your email address.")
    .regex(/^[^\s@]+@[^\s@]+\.[^\s@]+$/, "Enter a valid email address."),
  password: z.string().min(12, "Password must be at least 12 characters."),
});

export type LoginValues = z.infer<typeof loginSchema>;

export const departmentSchema = z.object({
  name: z.string().trim().min(2, "Enter at least 2 characters.").max(200, "Use 200 characters or fewer."),
  code: z.string().trim().max(50, "Use 50 characters or fewer.").optional().or(z.literal("")),
});

export type DepartmentValues = z.infer<typeof departmentSchema>;
