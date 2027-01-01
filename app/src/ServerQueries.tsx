import { gql, useMutation, useQuery, UseQueryArgs } from 'urql';
import {
  StatusEnum as ServerStatus,
  TypeEnum as ServerType,
} from './gql/graphql';
import type {
  AddCurseforgeServerMutation,
  AddCurseforgeServerMutationVariables,
  AddVanillaServerMutation,
  AddVanillaServerMutationVariables,
  GetServerByIdQuery,
  GetServersQuery,
  StartServerMutation,
  StartServerMutationVariables,
  StopServerMutation,
} from './gql/graphql';

export { ServerStatus, ServerType };

export type ImageData = ServerData['image'];

export type PortData = ServerData['ports'][number];

export type VolumeData = ServerData['volumes'][number];

export type ServerData = GetServersQuery['servers'][number];

export type ServerListData = GetServersQuery;

export type ServerInstanceData = GetServerByIdQuery;

export type ServerSuccess = Extract<
  StartServerMutation['startServer'],
  { server: { id: string } }
>;

export type ServerError = Extract<
  StartServerMutation['startServer'],
  { error: string }
>;

export type AddVanillaServer = AddVanillaServerMutation;

export type AddVanillaServerInput = AddVanillaServerMutationVariables;

export type AddCurseforgeServer = AddCurseforgeServerMutation;

export type AddCurseforgeServerInput = AddCurseforgeServerMutationVariables;

export type ServerIdInput = StartServerMutationVariables;

export type StartServer = StartServerMutation;

export type StopServer = StopServerMutation;

export const GET_SERVERS = gql`
  query GetServers {
    servers {
      created
      gameVersion
      id
      image {
        name
        tag
      }
      name
      owner
      ports {
        hostPort
        port
      }
      started
      status
      type
      volumes {
        name
        source
      }
    }
  }
`;

export const useGetServersQuery = (args?: UseQueryArgs) => {
  return useQuery<ServerListData>({
    ...args,
    query: GET_SERVERS,
  });
};

export const GET_SERVER_BY_ID = gql`
  query GetServerById($serverId: ID!) {
    server(serverId: $serverId) {
      created
      gameVersion
      id
      image {
        name
        tag
      }
      name
      owner
      ports {
        hostPort
        port
      }
      started
      status
      type
      volumes {
        name
        source
      }
    }
  }
`;

export const useGetServerByIdQuery = (args?: UseQueryArgs) => {
  return useQuery<ServerInstanceData>({
    ...args,
    query: GET_SERVER_BY_ID,
  });
};

export const ADD_VANILLA_SERVER = gql`
  mutation AddVanillaServer($name: String!, $version: String!) {
    addVanillaServer(server: { name: $name, version: $version }) {
      ... on ServerSuccess {
        server {
          id
        }
      }
      ... on ServerError {
        error
      }
    }
  }
`;

export const useAddVanillaServerMutation = () => {
  return useMutation<AddVanillaServer, AddVanillaServerInput>(
    ADD_VANILLA_SERVER
  );
};

export const ADD_CURSEFORGE_SERVER = gql`
  mutation AddCurseforgeServer($name: String!, $modpackId: String!) {
    addCurseforgeServer(server: { modpackId: $modpackId, name: $name }) {
      ... on ServerSuccess {
        server {
          id
        }
      }
      ... on ServerError {
        error
      }
    }
  }
`;

export const useAddCurseServerMutation = () => {
  return useMutation<AddCurseforgeServer, AddCurseforgeServerInput>(
    ADD_CURSEFORGE_SERVER
  );
};

export const START_SERVER = gql`
  mutation StartServer($serverId: ID!) {
    startServer(serverId: $serverId) {
      ... on ServerSuccess {
        server {
          id
        }
      }
      ... on ServerError {
        error
      }
    }
  }
`;

export const useStartServerMutation = () => {
  return useMutation<StartServer, ServerIdInput>(START_SERVER);
};

export const STOP_SERVER = gql`
  mutation StopServer($serverId: ID!) {
    stopServer(serverId: $serverId) {
      ... on ServerSuccess {
        server {
          id
        }
      }
      ... on ServerError {
        error
      }
    }
  }
`;

export const useStopServerMutation = () => {
  return useMutation<StopServer, ServerIdInput>(STOP_SERVER);
};
