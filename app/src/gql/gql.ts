/* eslint-disable */
import * as types from './graphql';
import type { TypedDocumentNode as DocumentNode } from '@graphql-typed-document-node/core';

/**
 * Map of all GraphQL operations in the project.
 *
 * This map has several performance disadvantages:
 * 1. It is not tree-shakeable, so it will include all operations in the project.
 * 2. It is not minifiable, so the string of a GraphQL query will be multiple times inside the bundle.
 * 3. It does not support dead code elimination, so it will add unused operations.
 *
 * Therefore it is highly recommended to use the babel or swc plugin for production.
 * Learn more about it here: https://the-guild.dev/graphql/codegen/plugins/presets/preset-client#reducing-bundle-size
 */
type Documents = {
    "query Modpacks($search: String, $page: Int) {\n  modpacks(search: $search, page: $page) {\n    categories\n    downloadCount\n    id\n    name\n    summary\n    thumbnailUrl\n  }\n}": typeof types.ModpacksDocument,
    "query Servers {\n  servers {\n    created\n    gameVersion\n    id\n    image {\n      name\n      tag\n    }\n    name\n    owner\n    ports {\n      hostPort\n      containerPort\n    }\n    started\n    status\n    type\n    volumes {\n      name\n      source\n    }\n  }\n}\n\nquery ServerById($serverId: ID!) {\n  server(serverId: $serverId) {\n    created\n    gameVersion\n    id\n    image {\n      name\n      tag\n    }\n    name\n    owner\n    ports {\n      hostPort\n      containerPort\n    }\n    started\n    status\n    type\n    volumes {\n      name\n      source\n    }\n  }\n}\n\nmutation AddVanillaServer($name: String!, $version: String!) {\n  addVanillaServer(server: {name: $name, version: $version}) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation AddCurseforgeServer($name: String!, $modpackId: String!) {\n  addCurseforgeServer(server: {modpackId: $modpackId, name: $name}) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation StartServer($serverId: ID!) {\n  startServer(serverId: $serverId) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation StopServer($serverId: ID!) {\n  stopServer(serverId: $serverId) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}": typeof types.ServersDocument,
    "query Versions {\n  versions\n}": typeof types.VersionsDocument,
};
const documents: Documents = {
    "query Modpacks($search: String, $page: Int) {\n  modpacks(search: $search, page: $page) {\n    categories\n    downloadCount\n    id\n    name\n    summary\n    thumbnailUrl\n  }\n}": types.ModpacksDocument,
    "query Servers {\n  servers {\n    created\n    gameVersion\n    id\n    image {\n      name\n      tag\n    }\n    name\n    owner\n    ports {\n      hostPort\n      containerPort\n    }\n    started\n    status\n    type\n    volumes {\n      name\n      source\n    }\n  }\n}\n\nquery ServerById($serverId: ID!) {\n  server(serverId: $serverId) {\n    created\n    gameVersion\n    id\n    image {\n      name\n      tag\n    }\n    name\n    owner\n    ports {\n      hostPort\n      containerPort\n    }\n    started\n    status\n    type\n    volumes {\n      name\n      source\n    }\n  }\n}\n\nmutation AddVanillaServer($name: String!, $version: String!) {\n  addVanillaServer(server: {name: $name, version: $version}) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation AddCurseforgeServer($name: String!, $modpackId: String!) {\n  addCurseforgeServer(server: {modpackId: $modpackId, name: $name}) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation StartServer($serverId: ID!) {\n  startServer(serverId: $serverId) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation StopServer($serverId: ID!) {\n  stopServer(serverId: $serverId) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}": types.ServersDocument,
    "query Versions {\n  versions\n}": types.VersionsDocument,
};

/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 *
 *
 * @example
 * ```ts
 * const query = gql(`query GetUser($id: ID!) { user(id: $id) { name } }`);
 * ```
 *
 * The query argument is unknown!
 * Please regenerate the types.
 */
export function gql(source: string): unknown;

/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "query Modpacks($search: String, $page: Int) {\n  modpacks(search: $search, page: $page) {\n    categories\n    downloadCount\n    id\n    name\n    summary\n    thumbnailUrl\n  }\n}"): (typeof documents)["query Modpacks($search: String, $page: Int) {\n  modpacks(search: $search, page: $page) {\n    categories\n    downloadCount\n    id\n    name\n    summary\n    thumbnailUrl\n  }\n}"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "query Servers {\n  servers {\n    created\n    gameVersion\n    id\n    image {\n      name\n      tag\n    }\n    name\n    owner\n    ports {\n      hostPort\n      containerPort\n    }\n    started\n    status\n    type\n    volumes {\n      name\n      source\n    }\n  }\n}\n\nquery ServerById($serverId: ID!) {\n  server(serverId: $serverId) {\n    created\n    gameVersion\n    id\n    image {\n      name\n      tag\n    }\n    name\n    owner\n    ports {\n      hostPort\n      containerPort\n    }\n    started\n    status\n    type\n    volumes {\n      name\n      source\n    }\n  }\n}\n\nmutation AddVanillaServer($name: String!, $version: String!) {\n  addVanillaServer(server: {name: $name, version: $version}) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation AddCurseforgeServer($name: String!, $modpackId: String!) {\n  addCurseforgeServer(server: {modpackId: $modpackId, name: $name}) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation StartServer($serverId: ID!) {\n  startServer(serverId: $serverId) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation StopServer($serverId: ID!) {\n  stopServer(serverId: $serverId) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}"): (typeof documents)["query Servers {\n  servers {\n    created\n    gameVersion\n    id\n    image {\n      name\n      tag\n    }\n    name\n    owner\n    ports {\n      hostPort\n      containerPort\n    }\n    started\n    status\n    type\n    volumes {\n      name\n      source\n    }\n  }\n}\n\nquery ServerById($serverId: ID!) {\n  server(serverId: $serverId) {\n    created\n    gameVersion\n    id\n    image {\n      name\n      tag\n    }\n    name\n    owner\n    ports {\n      hostPort\n      containerPort\n    }\n    started\n    status\n    type\n    volumes {\n      name\n      source\n    }\n  }\n}\n\nmutation AddVanillaServer($name: String!, $version: String!) {\n  addVanillaServer(server: {name: $name, version: $version}) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation AddCurseforgeServer($name: String!, $modpackId: String!) {\n  addCurseforgeServer(server: {modpackId: $modpackId, name: $name}) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation StartServer($serverId: ID!) {\n  startServer(serverId: $serverId) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}\n\nmutation StopServer($serverId: ID!) {\n  stopServer(serverId: $serverId) {\n    ... on ServerSuccess {\n      server {\n        id\n      }\n    }\n    ... on ServerError {\n      error\n    }\n  }\n}"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "query Versions {\n  versions\n}"): (typeof documents)["query Versions {\n  versions\n}"];

export function gql(source: string) {
  return (documents as any)[source] ?? {};
}

export type DocumentType<TDocumentNode extends DocumentNode<any, any>> = TDocumentNode extends DocumentNode<  infer TType,  any>  ? TType  : never;