// 결과가 없거나, 늦거나, 읽지 못했을 때 화면에 띄우는 말. 여기 말고 다른 곳에서는 만들지 않는다.
export const SLOW_AFTER = 400; // 0.4초가 지나도 답이 없으면 알린다
export const GIVE_UP_AFTER = 10000; // 10초가 지나면 실패로 본다

export const slow = (label) => `${label} 장례식장을 불러오고 있습니다.`;
export const failed = (label) => `${label} 목록을 불러오지 못했습니다. 연결을 확인하고 `;
export const retry = '다시 불러오기';

// 이름으로 찾았거나 공설만 골랐는데 한 곳도 없을 때
export const empty = (label, word) => (word
  ? `${label} 명부에 이름이 ‘${word}’인 장례식장이 없습니다. 지역이 맞는지 보고, 이름의 일부만 넣어 보세요.`
  : `${label}에는 공설 장례식장이 없습니다. 이웃 지역을 골라 보세요.`);

export const noPrice = (label) => `${label}에는 빈소료가 공개된 장례식장이 없습니다. 아래 번호로 전화해 물어보세요.`;
export const noDate = '돌아가신 시각을 넣어 주세요.';
export const oldWeek = (days) => `AI 답변이 ${days}일 전 측정입니다. 새 측정을 아직 받지 못했습니다.`;
