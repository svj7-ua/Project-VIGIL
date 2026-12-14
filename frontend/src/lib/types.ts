/** Domain types, taken from the schema generated from the backend (`npm run api:types`). */
import type { components } from "./api-types";

type S = components["schemas"];

export type User = S["UserOut"];
export type AuthStatus = S["AuthStatus"];
export type Project = S["ProjectOut"];
export type Target = S["TargetOut"];
export type Host = S["HostOut"];
export type Tag = S["TagOut"];
export type Port = S["PortOut"];
export type ProjectPort = S["ProjectPortOut"];
export type Service = S["ServiceOut"];
export type Observation = S["ObservationOut"];

export type ProjectStatus = Project["status"];
export type TargetType = Target["type"];
export type HostStatus = Host["status"];
export type PortState = Port["state"];
export type PortProtocol = Port["protocol"];

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export const PROJECT_STATUSES: ProjectStatus[] = ["planning", "active", "completed", "archived"];
export const TARGET_TYPES: TargetType[] = ["ipv4", "ipv6", "domain", "hostname", "cidr", "url"];
export const HOST_STATUSES: HostStatus[] = ["up", "down", "unknown"];
export const PORT_STATES: PortState[] = ["open", "closed", "filtered", "unknown"];
export const PORT_PROTOCOLS: PortProtocol[] = ["tcp", "udp"];
