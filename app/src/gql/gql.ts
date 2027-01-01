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
    "\n  query GetModpacks($search: String, $page: Int) {\n    modpacks(search: $search, page: $page) {\n      categories\n      downloadCount\n      id\n      name\n      summary\n      thumbnailUrl\n    }\n  }\n": typeof types.GetModpacksDocument,
    "\n  query GetServers {\n    servers {\n      created\n      gameVersion\n      id\n      image {\n        name\n        tag\n      }\n      name\n      owner\n      ports {\n        hostPort\n        port\n      }\n      started\n      status\n      type\n      volumes {\n        name\n        source\n      }\n    }\n  }\n": typeof types.GetServersDocument,
    "\n  query GetServerById($serverId: ID!) {\n    server(serverId: $serverId) {\n      created\n      gameVersion\n      id\n      image {\n        name\n        tag\n      }\n      name\n      owner\n      ports {\n        hostPort\n        port\n      }\n      started\n      status\n      type\n      volumes {\n        name\n        source\n      }\n    }\n  }\n": typeof types.GetServerByIdDocument,
    "\n  mutation AddVanillaServer($name: String!, $version: String!) {\n    addVanillaServer(server: { name: $name, version: $version }) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n": typeof types.AddVanillaServerDocument,
    "\n  mutation AddCurseforgeServer($name: String!, $modpackId: String!) {\n    addCurseforgeServer(server: { modpackId: $modpackId, name: $name }) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n": typeof types.AddCurseforgeServerDocument,
    "\n  mutation StartServer($serverId: ID!) {\n    startServer(serverId: $serverId) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n": typeof types.StartServerDocument,
    "\n  mutation StopServer($serverId: ID!) {\n    stopServer(serverId: $serverId) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n": typeof types.StopServerDocument,
    "\n  query GetVersions {\n    versions\n  }\n": typeof types.GetVersionsDocument,
};
const documents: Documents = {
    "\n  query GetModpacks($search: String, $page: Int) {\n    modpacks(search: $search, page: $page) {\n      categories\n      downloadCount\n      id\n      name\n      summary\n      thumbnailUrl\n    }\n  }\n": types.GetModpacksDocument,
    "\n  query GetServers {\n    servers {\n      created\n      gameVersion\n      id\n      image {\n        name\n        tag\n      }\n      name\n      owner\n      ports {\n        hostPort\n        port\n      }\n      started\n      status\n      type\n      volumes {\n        name\n        source\n      }\n    }\n  }\n": types.GetServersDocument,
    "\n  query GetServerById($serverId: ID!) {\n    server(serverId: $serverId) {\n      created\n      gameVersion\n      id\n      image {\n        name\n        tag\n      }\n      name\n      owner\n      ports {\n        hostPort\n        port\n      }\n      started\n      status\n      type\n      volumes {\n        name\n        source\n      }\n    }\n  }\n": types.GetServerByIdDocument,
    "\n  mutation AddVanillaServer($name: String!, $version: String!) {\n    addVanillaServer(server: { name: $name, version: $version }) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n": types.AddVanillaServerDocument,
    "\n  mutation AddCurseforgeServer($name: String!, $modpackId: String!) {\n    addCurseforgeServer(server: { modpackId: $modpackId, name: $name }) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n": types.AddCurseforgeServerDocument,
    "\n  mutation StartServer($serverId: ID!) {\n    startServer(serverId: $serverId) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n": types.StartServerDocument,
    "\n  mutation StopServer($serverId: ID!) {\n    stopServer(serverId: $serverId) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n": types.StopServerDocument,
    "\n  query GetVersions {\n    versions\n  }\n": types.GetVersionsDocument,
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
export function gql(source: "\n  query GetModpacks($search: String, $page: Int) {\n    modpacks(search: $search, page: $page) {\n      categories\n      downloadCount\n      id\n      name\n      summary\n      thumbnailUrl\n    }\n  }\n"): (typeof documents)["\n  query GetModpacks($search: String, $page: Int) {\n    modpacks(search: $search, page: $page) {\n      categories\n      downloadCount\n      id\n      name\n      summary\n      thumbnailUrl\n    }\n  }\n"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "\n  query GetServers {\n    servers {\n      created\n      gameVersion\n      id\n      image {\n        name\n        tag\n      }\n      name\n      owner\n      ports {\n        hostPort\n        port\n      }\n      started\n      status\n      type\n      volumes {\n        name\n        source\n      }\n    }\n  }\n"): (typeof documents)["\n  query GetServers {\n    servers {\n      created\n      gameVersion\n      id\n      image {\n        name\n        tag\n      }\n      name\n      owner\n      ports {\n        hostPort\n        port\n      }\n      started\n      status\n      type\n      volumes {\n        name\n        source\n      }\n    }\n  }\n"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "\n  query GetServerById($serverId: ID!) {\n    server(serverId: $serverId) {\n      created\n      gameVersion\n      id\n      image {\n        name\n        tag\n      }\n      name\n      owner\n      ports {\n        hostPort\n        port\n      }\n      started\n      status\n      type\n      volumes {\n        name\n        source\n      }\n    }\n  }\n"): (typeof documents)["\n  query GetServerById($serverId: ID!) {\n    server(serverId: $serverId) {\n      created\n      gameVersion\n      id\n      image {\n        name\n        tag\n      }\n      name\n      owner\n      ports {\n        hostPort\n        port\n      }\n      started\n      status\n      type\n      volumes {\n        name\n        source\n      }\n    }\n  }\n"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "\n  mutation AddVanillaServer($name: String!, $version: String!) {\n    addVanillaServer(server: { name: $name, version: $version }) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n"): (typeof documents)["\n  mutation AddVanillaServer($name: String!, $version: String!) {\n    addVanillaServer(server: { name: $name, version: $version }) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "\n  mutation AddCurseforgeServer($name: String!, $modpackId: String!) {\n    addCurseforgeServer(server: { modpackId: $modpackId, name: $name }) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n"): (typeof documents)["\n  mutation AddCurseforgeServer($name: String!, $modpackId: String!) {\n    addCurseforgeServer(server: { modpackId: $modpackId, name: $name }) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "\n  mutation StartServer($serverId: ID!) {\n    startServer(serverId: $serverId) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n"): (typeof documents)["\n  mutation StartServer($serverId: ID!) {\n    startServer(serverId: $serverId) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "\n  mutation StopServer($serverId: ID!) {\n    stopServer(serverId: $serverId) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n"): (typeof documents)["\n  mutation StopServer($serverId: ID!) {\n    stopServer(serverId: $serverId) {\n      ... on ServerSuccess {\n        server {\n          id\n        }\n      }\n      ... on ServerError {\n        error\n      }\n    }\n  }\n"];
/**
 * The gql function is used to parse GraphQL queries into a document that can be used by GraphQL clients.
 */
export function gql(source: "\n  query GetVersions {\n    versions\n  }\n"): (typeof documents)["\n  query GetVersions {\n    versions\n  }\n"];

export function gql(source: string) {
  return (documents as any)[source] ?? {};
}

export type DocumentType<TDocumentNode extends DocumentNode<any, any>> = TDocumentNode extends DocumentNode<  infer TType,  any>  ? TType  : never;