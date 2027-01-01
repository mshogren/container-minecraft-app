import { gql, useQuery, UseQueryArgs } from 'urql';
import type { VersionsQuery } from './gql/graphql';

export type VersionListData = VersionsQuery;

export const GET_VERSIONS = gql`
  query Versions {
    versions
  }
`;

export const useGetVersionsQuery = (args?: UseQueryArgs) => {
  return useQuery<VersionListData>({
    ...args,
    query: GET_VERSIONS,
  });
};
