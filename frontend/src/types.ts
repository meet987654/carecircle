// TypeScript shapes of the JSON the API returns. They mirror backend/app/schemas.py.

export type Category = "medicine" | "appointment" | "call" | "other";

/** A family member (MemberOut). */
export interface Member {
  id: number;
  name: string;
  relation: string | null;
}

/** The care recipient and their family (RecipientOut). */
export interface Recipient {
  id: number;
  name: string;
  display_name: string;
  timezone: string;
  members: Member[];
}

/** One task (TaskOut). Times are ISO strings in UTC. */
export interface Task {
  id: number;
  title: string;
  category: Category;
  notes: string | null;
  due_at: string;
  status: "pending" | "done";
  repeats_daily: boolean;
  completed_at: string | null;
  completed_by: Member | null;
}

/** GET /api/today: the three lists of the Today screen (TodayOut). */
export interface Today {
  date: string;
  timezone: string;
  now: string;
  overdue: Task[];
  due: Task[];
  done: Task[];
}

/** Body sent by the Add-task form (TaskCreate). */
export interface NewTask {
  title: string;
  category: Category;
  due_at: string; // naive "YYYY-MM-DDTHH:MM", read in the recipient's timezone
  repeats_daily: boolean;
  notes?: string;
}
