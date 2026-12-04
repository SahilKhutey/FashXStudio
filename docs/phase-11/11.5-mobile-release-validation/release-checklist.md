# Mobile Release Checklist

## Build & Config Audit
- [x] `mobile/app.config.ts` and `mobile/eas.json` audited (`com.fashxstudio.app.staging`, `CAMERA` only, `RECORD_AUDIO` blocked, `EXPO_PUBLIC_DEV_TOKEN_LOGIN=0` in staging/production)
- [ ] Android staging release candidate (`eas build --platform android --profile preview`)
- [ ] iOS staging release candidate (`eas build --platform ios --profile preview`)

## Physical Device Validation (`NOT RUN` / `BLOCKED`)
- [ ] Physical Android installation (`11.5.2`)
- [ ] Registration & Onboarding (`11.5.3`–`11.5.4`)
- [ ] Search & Product Detail (`11.5.5`–`11.5.6`)
- [ ] Photo Upload & Live VTO (`11.5.7`–`11.5.8`)
- [ ] Saved Looks & Merchant Redirect (`11.5.9`–`11.5.10`)
- [ ] Logout & Account Deletion (`11.5.11`–`11.5.12`)
- [ ] Poor Network & App Restart (`11.5.13`–`11.5.14`)
- [ ] Android Release Verification & iOS Critical Flows (`11.5.15`–`11.5.16`)
- [ ] Device & Defect Register (`11.5.17`)

## Final Decision
**BLOCKED** — physical Android/iOS device builds and live staging execution required.
