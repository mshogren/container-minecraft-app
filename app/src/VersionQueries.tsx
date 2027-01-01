import { gql, useQuery, UseQueryArgs } from 'urql';
import type { GetVersionsQuery } from './gql/graphql';

export type VersionListData = GetVersionsQuery;

export const GET_VERSIONS = gql`
  query GetVersions {
    versions
  }
`;

export const useGetVersionsQuery = (args?: UseQueryArgs) => {
  return useQuery<VersionListData>({
    ...args,
    query: GET_VERSIONS,
  });
};
