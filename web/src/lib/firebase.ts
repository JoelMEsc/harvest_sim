import { initializeApp, getApps } from 'firebase/app'
import { getFirestore } from 'firebase/firestore'

const firebaseConfig = {
  apiKey: 'AIzaSyDhxllanQmx4NjwoPgY2Vc6-0yrgdhn-_I',
  authDomain: 'harvest-db977.firebaseapp.com',
  projectId: 'harvest-db977',
  storageBucket: 'harvest-db977.firebasestorage.app',
  messagingSenderId: '596222210725',
  appId: '1:596222210725:web:f05b60baf3c67f9b46934c',
}

export const firebaseApp =
  getApps().length > 0 ? getApps()[0] : initializeApp(firebaseConfig)

export const db = getFirestore(firebaseApp)
